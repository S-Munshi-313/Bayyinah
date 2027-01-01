"""Inspect a supplied public certificate without connecting to its host."""

import base64
import json
import re
import ssl
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import sqlalchemy as sa

from app.connectors.domain_records import canonical_record_name
from app.connectors.cert_spotter import CertSpotterConnector, CertSpotterSubdomainConnector
from app.models.domain_runs import domain_runs
from app.models.entities import CollectionRun, Connector, Source
from app.models.investigations import evidence
from app.services.investigations import (
    InvestigationError, domain_in_scope, get_investigation, get_scope, insert_row, lock_investigation, utc_now,
)

SOURCE_KIND = "operator_certificate"
MAX_PEM_BYTES = 32 * 1024
PEM = re.compile(rb"-----BEGIN CERTIFICATE-----\r?\n([A-Za-z0-9+/=\r\n]+)-----END CERTIFICATE-----(?:\r?\n)?")


def inspect(payload, domain, include_subdomains):
    match = PEM.fullmatch(payload)
    if not match or len(payload) > MAX_PEM_BYTES:
        raise ValueError("Supply one public PEM certificate.")
    der = base64.b64decode(b"".join(match[1].split()), validate=True)
    decoder = getattr(ssl._ssl, "_test_decode_cert", None)
    if decoder is None:
        raise InvestigationError(503, "Certificate parsing requires a CPython build with the OpenSSL decoder.")
    with TemporaryDirectory(prefix="bayyinah-cert-") as temp:
        path = Path(temp) / "certificate.pem"
        path.write_bytes(payload)
        fields = decoder(str(path))

    names = set()
    for kind, value in fields.get("subjectAltName", ()):
        if kind != "DNS":
            continue
        wildcard = value.startswith("*.")
        name = canonical_record_name(value[2:] if wildcard else value)
        if wildcard and not include_subdomains or not domain_in_scope(name, domain, include_subdomains):
            continue
        names.add("*." + name if wildcard else name)
    if not names:
        raise ValueError("The certificate has no DNS subject alternative names in confirmed scope.")
    issuer = {key: value for group in fields["issuer"] for key, value in group
              if key in {"commonName", "organizationName"} and len(value) <= 200 and value.isprintable()}
    start, end = (datetime.fromtimestamp(ssl.cert_time_to_seconds(fields[key]), timezone.utc)
                  for key in ("notBefore", "notAfter"))
    if start > end:
        raise ValueError("Certificate validity dates are inconsistent.")
    return {"names": sorted(names), "issuer": issuer, "valid_from": start,
            "valid_until": end, "certificate_sha256": sha256(der).hexdigest()}


def save(db, case_id, payload, source):
    with db.begin():
        lock_investigation(db, case_id)
        case = get_investigation(db, case_id)
        scope = get_scope(db, case_id)
        if scope is None or case["archived_at"] is not None:
            raise InvestigationError(409, "An active investigation with confirmed scope is required.")
        try:
            inspect(payload, case["root_domain"], scope["include_subdomains"])
        except ssl.SSLError as exc:
            raise InvestigationError(422, "Could not decode the supplied PEM certificate.") from exc
        except (ValueError, OverflowError, KeyError) as exc:
            raise InvestigationError(422, "Supply one valid public PEM certificate with a DNS name in scope.") from exc
        digest = sha256(payload).hexdigest()
        key = sha256(payload + b"\0" + source.encode()).hexdigest()
        prior = db.execute(sa.select(evidence.c.id, evidence.c.payload_sha256, evidence.c.payload_bytes).where(
            evidence.c.investigation_id == case_id, evidence.c.source_kind == SOURCE_KIND, evidence.c.source_event_key == key,
        )).one_or_none()
        if prior:
            if prior.payload_sha256 != digest or prior.payload_bytes != payload:
                raise InvestigationError(409, "Saved certificate evidence failed its integrity check.")
            return {"evidence_id": prior.id, "duplicate": True}
        now = utc_now()
        evidence_id = insert_row(db, evidence, investigation_id=case_id, scope_id=scope["id"],
                                 source_event_key=key, source_kind=SOURCE_KIND, source_label=source,
                                 payload_bytes=payload, payload_sha256=digest, media_type="application/x-pem-file",
                                 source_event_at=now, ingested_at=now)
        return {"evidence_id": evidence_id, "duplicate": False}


def list_saved(db, case_id, skip, limit):
    case = get_investigation(db, case_id)
    scope = get_scope(db, case_id)
    condition = sa.and_(evidence.c.investigation_id == case_id, evidence.c.source_kind == SOURCE_KIND)
    total = db.scalar(sa.select(sa.func.count()).select_from(evidence).where(condition))
    rows = db.execute(sa.select(evidence).where(condition).order_by(
        evidence.c.ingested_at.desc(), evidence.c.id.desc(),
    ).offset(skip).limit(limit)).mappings()
    now = utc_now().replace(tzinfo=timezone.utc)
    items = []
    for row in rows:
        item = {"id": row["id"], "evidence_id": row["id"], "source": row["source_label"],
                "imported_at": row["ingested_at"].replace(tzinfo=timezone.utc)}
        try:
            payload = row["payload_bytes"]
            if scope is None or sha256(payload).hexdigest() != row["payload_sha256"]:
                raise ValueError("Evidence failed integrity checks.")
            item.update(inspect(payload, case["root_domain"], scope["include_subdomains"]))
            item["validity"] = ("not_yet_valid" if now < item["valid_from"] else
                                "expired" if now > item["valid_until"] else "within_dates")
        except (ValueError, ssl.SSLError, InvestigationError, OverflowError, KeyError):
            item["validity"] = "unavailable"
        items.append(item)
    return {"total": total, "skip": skip, "limit": limit, "items": items}


def latest_public(db, case_id, domain, connector=CertSpotterConnector):
    row = db.execute(sa.select(evidence).select_from(domain_runs).join(
        CollectionRun, CollectionRun.id == domain_runs.c.run_id,
    ).join(Source, Source.id == CollectionRun.source_id).join(
        Connector, Connector.id == Source.connector_id,
    ).join(evidence, sa.and_(evidence.c.id == domain_runs.c.evidence_id,
                            evidence.c.investigation_id == domain_runs.c.investigation_id)).where(
        domain_runs.c.investigation_id == case_id, CollectionRun.status == "completed",
        Connector.name == connector.name,
    ).order_by(evidence.c.ingested_at.desc(), domain_runs.c.run_id.desc()).limit(1)).mappings().one_or_none()
    if row is None:
        return None
    payload = row["payload_bytes"]
    if sha256(payload).hexdigest() != row["payload_sha256"]:
        return {"status": "unavailable"}
    extract = json.loads(payload)
    if extract["domain"] != domain:
        return {"status": "unavailable"}
    now = utc_now().replace(tzinfo=timezone.utc)
    items = []
    retrieved = row["ingested_at"].replace(tzinfo=timezone.utc)
    for index, item in enumerate(extract["issuances"]):
        start, end = (datetime.fromisoformat(item[key]) for key in ("valid_from", "valid_until"))
        items.append({
            **item, "evidence_id": row["id"], "locator": f"/issuances/{index}",
            "source": row["source_label"], "retrieved_at": retrieved,
            "validity": "not_yet_valid" if now < start else "expired" if now > end else "within_dates",
        })
    return {"status": "observed" if items else "no_records", "coverage": extract["coverage"],
            "evidence_id": row["id"], "retrieved_at": retrieved, "source": row["source_label"], "items": items}


def latest_subdomains(db, case_id, domain):
    result = latest_public(db, case_id, domain, CertSpotterSubdomainConnector)
    if result and "items" in result:
        names = {}
        for item in result.pop("items"):
            for name in item["names"]:
                names.setdefault(name, []).append(item["locator"])
        result["names"] = [{"name": name, "locators": locators} for name, locators in sorted(names.items())]
    return result
