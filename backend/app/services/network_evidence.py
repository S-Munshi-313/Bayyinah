"""Process authorized records from a server-configured local source."""

import json
import stat
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Literal
from xml.etree import ElementTree as ET

import sqlalchemy as sa
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator

from app.core.config import settings
from app.models.investigations import evidence
from app.services.inventory import unique_object
from app.services.investigations import (
    InvestigationError, canonical_domain, domain_in_scope, get_investigation,
    get_scope, insert_row, lock_investigation, utc_now,
)

SOURCE = "authorized_network_record"


class Port(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    host: str = Field(max_length=254)
    port: int = Field(ge=1, le=65535)
    protocol: Literal["tcp", "udp"]
    state: Literal["open", "closed", "filtered", "unfiltered", "open|filtered", "closed|filtered", "unknown"]
    service: str | None = Field(default=None, pattern=r"^[a-zA-Z0-9_.+/-]{1,48}$")
    product: str | None = Field(default=None, max_length=100)
    version: str | None = Field(default=None, max_length=100)

    @field_validator("product", "version")
    @classmethod
    def validate_label(cls, value):
        if value is not None and (not value.isprintable() or not value.strip()):
            raise ValueError("Invalid service label.")
        return value

    @field_validator("host")
    @classmethod
    def normalize_host(cls, value):
        return canonical_domain(value)


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    source: str = Field(pattern=r"^[\w .,&'()+/-]{1,100}$")
    observed_at: AwareDatetime
    records: list[Port] = Field(min_length=1, max_length=200)


def decode(payload):
    if payload.decode("utf-8-sig").lstrip().startswith("<"):
        return decode_nmap(payload)
    fields = json.loads(payload.decode("utf-8"), object_pairs_hook=unique_object)
    record = Record.model_validate_json(json.dumps(fields))
    if not record.source.strip():
        raise ValueError("Missing source label.")
    return record


def decode_nmap(payload):
    text = payload.decode("utf-8-sig").replace("<!DOCTYPE nmaprun>", "", 1)
    if "<!" in text:
        raise ValueError("XML declarations and entity definitions are unsupported.")
    try:
        root = ET.fromstring(text)
        if root.tag != "nmaprun" or root.get("scanner") != "nmap" or root.find(".//script") is not None:
            raise ValueError("Expected a sanitized Nmap report without script output.")
        observed = datetime.fromtimestamp(int(root.attrib["start"]), timezone.utc)
        records = []
        for host in root.findall("host"):
            names = sorted({canonical_domain(node.attrib["name"]) for node in host.findall("hostnames/hostname")})
            if not names:
                raise ValueError("Each host needs a DNS name to check scope.")
            for port in host.findall("ports/port"):
                state = port.find("state")
                if state is None:
                    raise ValueError("Port state is missing.")
                service = port.find("service")
                details = {} if service is None else service.attrib
                for name in names:
                    records.append(Port(
                        host=name, port=int(port.attrib["portid"]), protocol=port.attrib["protocol"],
                        state=state.attrib["state"], service=details.get("name"),
                        product=details.get("product"), version=details.get("version"),
                    ))
                    if len(records) > 200:
                        raise ValueError("Too many port observations.")
        # Include names from hosts with no displayed ports in the scope check.
        hosts = {canonical_domain(node.attrib["name"]) for node in root.findall("host/hostnames/hostname")}
        return Record(source="Authorized Nmap assessment record", observed_at=observed, records=records), hosts
    except (ET.ParseError, KeyError, OverflowError, OSError) as exc:
        raise ValueError("Invalid Nmap XML.") from exc


def availability(case, scope):
    if scope is None or case["archived_at"] is not None:
        return "Confirm scope on an active investigation first."
    if not settings.network_evidence_file or settings.network_evidence_domain != case["root_domain"]:
        return "No authorized network assessment source is configured for this domain."
    return None


def collect(db, investigation_id):
    with db.begin():
        lock_investigation(db, investigation_id)
        case = get_investigation(db, investigation_id)
        scope = get_scope(db, investigation_id)
        reason = availability(case, scope)
        if reason:
            raise InvestigationError(409, reason)
        path = Path(settings.network_evidence_file)
        limit = min(settings.evidence_max_bytes, 64 * 1024)
        try:
            if not stat.S_ISREG(path.stat().st_mode):
                raise OSError("Expected a regular file.")
            with path.open("rb") as stream:
                payload = stream.read(limit + 1)
        except OSError as exc:
            raise InvestigationError(503, "The configured network assessment record could not be read.") from exc
        if len(payload) > limit:
            raise InvestigationError(413, "The network assessment record exceeds the evidence limit.")
        try:
            decoded = decode(payload)
        except (ValueError, RecursionError) as exc:
            raise InvestigationError(422, "The configured network assessment record is invalid.") from exc
        is_xml = isinstance(decoded, tuple)
        record, hosts = decoded if is_xml else (decoded, {port.host for port in decoded.records})
        if any(not domain_in_scope(host, case["root_domain"], scope["include_subdomains"]) for host in hosts):
            raise InvestigationError(422, "The report contains a host outside the confirmed investigation scope.")
        digest = sha256(payload).hexdigest()
        previous = db.execute(sa.select(evidence.c.id, evidence.c.payload_bytes, evidence.c.payload_sha256).where(
            evidence.c.investigation_id == investigation_id, evidence.c.source_kind == SOURCE,
            evidence.c.source_event_key == digest,
        )).one_or_none()
        if previous:
            if previous.payload_bytes != payload or previous.payload_sha256 != digest:
                raise InvestigationError(409, "Saved network evidence failed its integrity check.")
            return {"evidence_id": previous.id, "duplicate": True}
        evidence_id = insert_row(
            db, evidence, investigation_id=investigation_id, scope_id=scope["id"], source_kind=SOURCE,
            source_label=record.source.strip(), source_event_key=digest,
            media_type="application/xml" if is_xml else "application/json",
            payload_bytes=payload, payload_sha256=digest, ingested_at=utc_now(),
            source_event_at=record.observed_at.astimezone(timezone.utc).replace(tzinfo=None),
        )
        return {"evidence_id": evidence_id, "duplicate": False}


def describe(row):
    item = {key: value for key, value in row.items() if key != "payload_bytes"}
    item["evidence_id"] = row["id"]
    item["basis"] = "reported"
    try:
        if sha256(row["payload_bytes"]).hexdigest() != row["payload_sha256"]:
            raise ValueError("Digest mismatch.")
        decoded = decode(row["payload_bytes"])
    except (ValueError, RecursionError):
        return {**item, "unavailable": True}
    is_xml = isinstance(decoded, tuple)
    record = decoded[0] if is_xml else decoded
    return {**item, "format": "nmap_xml" if is_xml else "json", "ports": [
        {**port.model_dump(), "locator": None if is_xml else f"/records/{index}"}
        for index, port in enumerate(record.records)
    ]}
