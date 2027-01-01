"""Assess a scoped response from an explicitly configured HTTP source."""

import json
import re
import socket
from datetime import timezone
from hashlib import sha256
from http.client import HTTPSConnection, HTTPException
from ipaddress import ip_address

import sqlalchemy as sa
import httpx
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from app.models.investigations import evidence
from app.core.config import settings
from app.services.inventory import unique_object
from app.services.investigations import (
    InvestigationError, canonical_domain, domain_in_scope, get_investigation,
    get_scope, insert_row, lock_investigation, utc_now,
)

SOURCE = "operator_http_headers"
HEADERS = {
    "strict-transport-security": "Tells browsers to use HTTPS for this host.",
    "content-security-policy": "Defines what resources browsers may load or execute.",
    "x-content-type-options": "Can prevent browsers from guessing a resource's content type.",
    "x-frame-options": "Can restrict which pages may embed this response.",
    "referrer-policy": "Controls how much referring URL information browsers send.",
    "permissions-policy": "Controls access to browser features.",
}
FIXTURE_HOST = "headers-demo.test"
RECOMMENDATIONS = {
    "strict-transport-security": "Consider HSTS once HTTPS works reliably for the intended host.",
    "content-security-policy": "Define which resources the page needs, then test a restrictive policy.",
    "x-content-type-options": "Set nosniff and serve resources with the correct content type.",
    "x-frame-options": "Review framing restrictions in CSP frame-ancestors or X-Frame-Options.",
    "referrer-policy": "Choose a referrer policy that limits disclosure across origins.",
    "permissions-policy": "Restrict browser features the page does not need.",
}


def availability(case, scope):
    if scope is None or case["archived_at"] is not None:
        return "Confirm scope on an active investigation first."
    if settings.environment in {"development", "test"}:
        if case["root_domain"] == FIXTURE_HOST and settings.http_headers_fixture_port:
            return None
        if case["root_domain"] == settings.http_headers_authorized_host:
            return None
    return "Set HTTP_HEADERS_AUTHORIZED_HOST to this exact domain in the local server configuration, then restart."


def read_public_response(host):
    # Pin the validated address while retaining TLS hostname verification and SNI.
    addresses = {ip_address(row[4][0]) for row in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
    if not addresses or any(not address.is_global or address.is_multicast
                            or getattr(address, "ipv4_mapped", None) for address in addresses):
        raise ValueError("The host must resolve only to public unicast addresses.")
    address = min(addresses, key=lambda value: (value.version, int(value)))
    with_connection = HTTPSConnection(host, timeout=5)
    with_connection._create_connection = lambda _, timeout, source: socket.create_connection(
        (str(address), 443), timeout, source,
    )
    try:
        with_connection.request("GET", "/", headers={"User-Agent": "Bayyinah-Header-Assessment"})
        response = with_connection.getresponse()
        return response.status, response.getheaders()
    finally:
        with_connection.close()


async def capture(db, case_id):
    case = get_investigation(db, case_id)
    reason = availability(case, get_scope(db, case_id))
    db.rollback()
    if reason:
        raise InvestigationError(409, reason)
    host = case["root_domain"]
    fixture = host == FIXTURE_HOST and settings.http_headers_fixture_port is not None
    try:
        if fixture:
            url = f"http://127.0.0.1:{settings.http_headers_fixture_port}/"
            async with httpx.AsyncClient(timeout=5, trust_env=False, follow_redirects=False) as client:
                async with client.stream("GET", url) as response:
                    status, received = response.status_code, response.headers.multi_items()
        else:
            status, received = await run_in_threadpool(read_public_response, host)
    except ValueError as exc:
        raise InvestigationError(422, "The configured host must resolve only to public unicast addresses.") from exc
    except (httpx.HTTPError, OSError, HTTPException) as exc:
        raise InvestigationError(502, "Could not retrieve the response. Check DNS, HTTPS availability, or the loopback fixture.") from exc
    headers = {}
    for name in HEADERS:
        values = [value for key, value in received if key.lower() == name]
        if not values:
            continue
        value = ", ".join(values)
        if not re.fullmatch(
            r"(?i)(?:nosniff|deny|sameorigin|no-referrer|strict-origin(?:-when-cross-origin)?|"
            r"max-age=[0-9]{1,12}(?:; *(?:includesubdomains|preload))*|"
            r"default-src '(?:self|none)')", value,
        ):
            value = "[redacted]"
        headers[name] = value
    payload = json.dumps({
        "host": host, "scheme": "http" if fixture else "https", "status": status,
        "observed_at": utc_now().replace(tzinfo=timezone.utc).isoformat(),
        "source": "Controlled loopback HTTP response" if fixture else "Direct HTTPS response",
        "complete": True, "headers": headers,
    }).encode()
    return save(db, case_id, payload)


class Snapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    host: str = Field(max_length=254)
    scheme: str = Field(pattern="^(http|https)$")
    status: int = Field(ge=100, le=599)
    observed_at: AwareDatetime
    source: str = Field(pattern=r"^[\w .,&'()+/-]{1,100}$")
    complete: bool = False
    redirect_host: str | None = Field(default=None, max_length=254)
    headers: dict[str, str] = Field(max_length=len(HEADERS))


def decode(payload):
    fields = json.loads(payload.decode("utf-8"), object_pairs_hook=unique_object)
    snapshot = Snapshot.model_validate_json(json.dumps(fields))
    names = [key.lower() for key in snapshot.headers]
    if len(set(names)) != len(names) or set(names) - HEADERS.keys():
        raise ValueError("Unsupported or duplicate header.")
    if any(len(value) > 4096 or not value.strip() or not value.isprintable() or "@" in value
           for value in snapshot.headers.values()):
        raise ValueError("Invalid or private header value.")
    if not snapshot.source.strip():
        raise ValueError("Missing source.")
    snapshot.host = canonical_domain(snapshot.host)
    if snapshot.redirect_host is not None:
        if not 300 <= snapshot.status <= 399 or snapshot.status == 304:
            raise ValueError("Redirect host requires a redirect status.")
        snapshot.redirect_host = canonical_domain(snapshot.redirect_host)
    return snapshot


def save(db, case_id, payload):
    try:
        snapshot = decode(payload)
    except (ValueError, RecursionError) as exc:
        raise InvestigationError(422, "Use the documented public headers extract. Remove cookies, credentials and unsupported fields.") from exc
    digest = sha256(payload).hexdigest()
    with db.begin():
        lock_investigation(db, case_id)
        case = get_investigation(db, case_id)
        scope = get_scope(db, case_id)
        if scope is None or case["archived_at"] is not None:
            raise InvestigationError(409, "An active investigation with confirmed scope is required.")
        if not domain_in_scope(snapshot.host, case["root_domain"], scope["include_subdomains"]):
            raise InvestigationError(422, "The response host is outside the confirmed scope.")
        if snapshot.redirect_host and not domain_in_scope(snapshot.redirect_host, case["root_domain"], scope["include_subdomains"]):
            raise InvestigationError(422, "Omit the redirect host when it is outside the confirmed scope.")
        prior = db.execute(sa.select(evidence.c.id, evidence.c.payload_bytes, evidence.c.payload_sha256).where(
            evidence.c.investigation_id == case_id, evidence.c.source_kind == SOURCE,
            evidence.c.source_event_key == digest,
        )).one_or_none()
        if prior:
            if prior.payload_bytes != payload or prior.payload_sha256 != digest:
                raise InvestigationError(409, "Saved HTTP evidence failed its integrity check.")
            return {"evidence_id": prior.id, "duplicate": True}
        evidence_id = insert_row(
            db, evidence, investigation_id=case_id, scope_id=scope["id"], source_kind=SOURCE,
            source_label=snapshot.source.strip(), source_event_key=digest, media_type="application/json",
            payload_bytes=payload, payload_sha256=digest, ingested_at=utc_now(),
            source_event_at=snapshot.observed_at.astimezone(timezone.utc).replace(tzinfo=None),
        )
        return {"evidence_id": evidence_id, "duplicate": False}


def describe(row):
    payload = row["payload_bytes"]
    item = {key: value for key, value in row.items() if key != "payload_bytes"}
    item["evidence_id"] = row["id"]
    try:
        if sha256(payload).hexdigest() != row["payload_sha256"]:
            raise ValueError("Invalid digest.")
        snapshot = decode(payload)
    except (ValueError, RecursionError, InvestigationError):
        return {**item, "unavailable": True}
    observed = {key.lower(): (key, value) for key, value in snapshot.headers.items()}
    checks = []
    for name, purpose in HEADERS.items():
        entry = observed.get(name)
        state = "observed" if entry else "absent" if snapshot.complete else "unavailable"
        checks.append({"name": name, "purpose": purpose, "state": state,
                       "value": entry[1] if entry else None,
                       "recommendation": RECOMMENDATIONS[name] if state == "absent" and snapshot.status == 200
                       and (name != "strict-transport-security" or snapshot.scheme == "https") else None,
                       "locator": "/headers/" + entry[0] if entry else None})
    return {**item, "host": snapshot.host, "scheme": snapshot.scheme, "status": snapshot.status,
            "coverage_grade": "FFEDCBA"[len(observed)] if snapshot.complete and snapshot.scheme == "https"
            and 200 <= snapshot.status < 300 else None,
            "coverage": {state: sum(check["state"] == state for check in checks)
                         for state in ("observed", "absent", "unavailable")},
            "redirect_host": snapshot.redirect_host, "complete": snapshot.complete, "checks": checks}
