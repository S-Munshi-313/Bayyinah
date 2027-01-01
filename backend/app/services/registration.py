"""Import and summarize scoped public registration extracts."""

import json
import re
from datetime import datetime, timezone
from hashlib import sha256

import sqlalchemy as sa

from app.connectors.domain_records import canonical_record_name, unique_fields
from app.connectors.verisign_rdap import EVENT_FIELDS, STATUSES
from app.models.investigations import evidence
from app.models.registration import registration_observations
from app.services.investigations import InvestigationError, get_investigation, get_scope, insert_row, lock_investigation, utc_now

SOURCE = "operator_registration"
DATES = (*EVENT_FIELDS.values(), "reported_expires_at")
LISTS = ("status", "nameservers")
FIELDS = ("registrar_name", "registrar_iana_id", *DATES, *LISTS, "dnssec_delegation_signed")
LABEL = re.compile(r"[\w .,&'()+/-]{1,100}")


def normalized(field, value):
    if field in DATES:
        date = datetime.fromisoformat(value)
        if date.utcoffset() is None:
            raise ValueError("Timestamp requires an offset.")
        return date.astimezone(timezone.utc).isoformat()
    if field == "dnssec_delegation_signed":
        if type(value) is not bool:
            raise ValueError("Expected a boolean.")
        return str(value).lower()
    if field == "registrar_iana_id":
        if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,10}", value) or int(value) == 0:
            raise ValueError("Invalid registrar ID.")
        return str(int(value))
    if field == "nameservers":
        name = canonical_record_name(value)
        if len(name) > 100:
            raise ValueError("Nameserver exceeds the observation length limit.")
        return name
    if field == "status":
        value = " ".join(value.lower().split())
        if value not in STATUSES:
            raise ValueError("Unsupported status.")
        return value
    if not isinstance(value, str) or not LABEL.fullmatch(value) or not value.strip():
        raise ValueError("Invalid public label.")
    return value.strip()


def import_extract(db, investigation_id, payload):
    try:
        doc = json.loads(payload.decode("utf-8"), object_pairs_hook=unique_fields)
        if not isinstance(doc, dict) or doc.keys() - {"domain", "source", "observed_at", *FIELDS}:
            raise ValueError("Unexpected extract fields.")
        domain = canonical_record_name(doc["domain"])
        source = normalized("registrar_name", doc["source"])
        observed = datetime.fromisoformat(normalized("registered_at", doc["observed_at"])).replace(tzinfo=None)
        observations = []
        for field in FIELDS:
            if field not in doc:
                continue
            values = doc[field] if field in LISTS else [doc[field]]
            if not isinstance(values, list) or not 1 <= len(values) <= 32:
                raise ValueError("Invalid field length.")
            entries = [normalized(field, value) for value in values]
            if len(set(entries)) != len(entries):
                raise ValueError("Repeated field value.")
            for index, value in enumerate(entries):
                locator = f"/{field}/{index}" if field in LISTS else f"/{field}"
                observations.append(dict(field=field, value=value, evidence_locator=locator))
        if not observations:
            raise ValueError("Extract has no observations.")
    except (ValueError, TypeError, AttributeError, KeyError, OverflowError, RecursionError) as exc:
        raise InvestigationError(422, "Invalid registration extract. Check the documented public fields and timestamps.") from exc

    digest = sha256(payload).hexdigest()
    with db.begin():
        lock_investigation(db, investigation_id)
        case = get_investigation(db, investigation_id)
        scope = get_scope(db, investigation_id)
        if scope is None or case["archived_at"] is not None:
            raise InvestigationError(409, "An active investigation with confirmed scope is required.")
        if domain != case["root_domain"]:
            raise InvestigationError(422, "The file domain must match the confirmed investigation exactly.")
        stored = db.execute(sa.select(evidence.c.id, evidence.c.payload_bytes).where(
            evidence.c.investigation_id == investigation_id, evidence.c.source_kind == SOURCE,
            evidence.c.source_event_key == digest,
        )).one_or_none()
        if stored:
            if stored.payload_bytes != payload:
                raise InvestigationError(409, "Saved evidence failed integrity verification.")
            return {"evidence_id": stored.id, "duplicate": True}
        evidence_id = insert_row(db, evidence, investigation_id=investigation_id, scope_id=scope["id"],
                                 source_kind=SOURCE, source_label=source, source_event_key=digest,
                                 media_type="application/json", payload_bytes=payload, payload_sha256=digest,
                                 source_event_at=observed, ingested_at=utc_now())
        db.execute(registration_observations.insert(), [
            dict(row, investigation_id=investigation_id, evidence_id=evidence_id, observed_at=observed)
            for row in observations
        ])
        return {"evidence_id": evidence_id, "duplicate": False}


def summary(db, investigation_id, domain, now):
    obs = registration_observations.c
    ev = evidence.c
    query = sa.select(obs.field, obs.value, obs.observed_at, obs.evidence_locator, ev.source_kind,
                      ev.source_label, ev.id.label("evidence_id")).join(
        evidence, sa.and_(ev.id == obs.evidence_id, ev.investigation_id == obs.investigation_id),
    ).where(obs.investigation_id == investigation_id, obs.field.in_(FIELDS)).order_by(
        obs.observed_at.desc(), ev.id.desc(), obs.id,
    )
    # Keep the newest observation time per field. Only equal-time claims are compared for disagreement.
    claims = {field: {} for field in FIELDS}
    times = {}
    for row in db.execute(query):
        if times.setdefault(row.field, row.observed_at) != row.observed_at:
            continue
        by_evidence = claims[row.field]
        claim = by_evidence.setdefault(row.evidence_id, {
            "source": row.source_label, "source_kind": row.source_kind, "evidence_id": row.evidence_id,
            "observed_at": row.observed_at.replace(tzinfo=timezone.utc), "values": [], "locators": [],
        })
        claim["values"].append(row.value)
        claim["locators"].append(row.evidence_locator)
    fields = []
    for field, sources in claims.items():
        distinct = set()
        for claim in sources.values():
            values = claim["values"]
            if field == "registrar_name":
                values = [value.casefold() for value in values]
            distinct.add(tuple(sorted(set(values))))
        state = "conflicting" if len(distinct) > 1 else "observed" if distinct else "unavailable"
        days = None
        if state == "observed" and field in {"registered_at", "registry_expires_at", "registrar_expires_at", "reported_expires_at"}:
            date = datetime.fromisoformat(next(iter(distinct))[0])
            delta = (now - date) if field == "registered_at" else (date - now)
            if field != "registered_at" or delta.total_seconds() >= 0:
                days = delta.days
        fields.append({"field": field, "state": state, "claims": list(sources.values()), "derived_days": days})
    return {"domain": domain, "as_of": now, "fields": fields}
