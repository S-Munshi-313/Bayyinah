"""Compare retained registration observations from matching RDAP snapshots."""

import json
from datetime import datetime, timezone
from hashlib import sha256

import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.connectors.domain_records import canonical_record_name, unique_fields
from app.connectors.verisign_rdap import EVENT_FIELDS, STATUSES, VerisignRDAPConnector
from app.models.domain_runs import domain_runs
from app.models.entities import CollectionRun, Connector, Source
from app.models.investigations import evidence
from app.models.registration import registration_observations

FIELDS = ("status", "registrar_iana_id", *EVENT_FIELDS.values())


def compare_value(previous, current, *, has_previous):
    if not has_previous:
        return "no_previous_snapshot"
    if previous is None or current is None:
        return "insufficient_evidence"
    return "unchanged" if previous == current else "changed"


def normalize(field, values):
    if not values:
        return None
    if field == "status":
        statuses = {" ".join(value.casefold().split()) for value in values}
        return sorted(statuses) if statuses <= STATUSES else None
    try:
        if field == "registrar_iana_id":
            if any(not value.isascii() or not value.isdecimal() or not 0 < int(value) < 10**10
                   for value in values):
                return None
            normalized = {str(int(value)) for value in values}
        else:
            dates = [datetime.fromisoformat(value) for value in values]
            if any(date.utcoffset() is None for date in dates):
                return None
            normalized = {date.astimezone(timezone.utc).isoformat() for date in dates}
    except (ValueError, OverflowError):
        return None
    return normalized.pop() if len(normalized) == 1 else None


def extract_for_domain(snapshot, domain):
    if sha256(snapshot.payload_bytes).hexdigest() != snapshot.payload_sha256:
        return None
    try:
        extract = json.loads(snapshot.payload_bytes, object_pairs_hook=unique_fields)
        if (isinstance(extract, dict) and "http_status" not in extract
                and canonical_record_name(extract.get("domain")) == domain):
            return extract
    except (ValueError, RecursionError):
        pass
    return None


def snapshot_values(db, investigation_id, evidence_id, extract):
    table = registration_observations
    rows = db.execute(sa.select(table.c.field, table.c.value, table.c.evidence_locator).where(
        table.c.investigation_id == investigation_id, table.c.evidence_id == evidence_id,
        table.c.field.in_(FIELDS),
    ))
    values = {field: [] for field in FIELDS}
    invalid = set()
    for field, value, locator in rows:
        if field == "status":
            parts = locator.split("/")
            statuses = extract.get("status")
            if (len(parts) != 3 or parts[:2] != ["", "status"] or not parts[2].isascii()
                    or not parts[2].isdecimal() or not isinstance(statuses, list)
                    or int(parts[2]) >= len(statuses) or statuses[int(parts[2])] != value):
                invalid.add(field)
                continue
        elif locator != "/" + field or extract.get(field) != value:
            invalid.add(field)
            continue
        values[field].append(value)
    # A partial set of typed status rows cannot establish a status change.
    if isinstance(extract.get("status"), list) and len(extract["status"]) != len(values["status"]):
        invalid.add("status")
    return {field: None if field in invalid else normalize(field, entries) for field, entries in values.items()}


def compare_snapshots(db: Session, investigation_id: int, domain: str):
    fields = registration_observations.c
    query = (
        sa.select(evidence.c.id.label("evidence_id"), evidence.c.ingested_at.label("retrieved_at"),
                  evidence.c.payload_bytes, evidence.c.payload_sha256, evidence.c.source_label,
                  CollectionRun.source_id)
        .select_from(domain_runs)
        .join(CollectionRun, CollectionRun.id == domain_runs.c.run_id)
        .join(Source, Source.id == CollectionRun.source_id)
        .join(Connector, Connector.id == Source.connector_id)
        .join(evidence, sa.and_(evidence.c.id == domain_runs.c.evidence_id,
                                evidence.c.investigation_id == domain_runs.c.investigation_id))
        .where(domain_runs.c.investigation_id == investigation_id, domain_runs.c.payload_is_extract.is_(True),
               Connector.name == VerisignRDAPConnector.name, CollectionRun.status == "completed",
               CollectionRun.records_collected > 0,
               sa.exists().where(fields.investigation_id == investigation_id, fields.evidence_id == evidence.c.id))
        .order_by(evidence.c.ingested_at.desc(), domain_runs.c.run_id.desc())
        .execution_options(yield_per=16)
    )
    selected = []
    snapshots = db.execute(query).mappings()
    try:
        for snapshot in snapshots:
            if selected and snapshot.source_id != selected[0][0].source_id:
                continue
            extract = extract_for_domain(snapshot, domain)
            if extract is None:
                continue
            values = snapshot_values(db, investigation_id, snapshot.evidence_id, extract)
            if not any(value is not None for value in values.values()):
                continue
            selected.append((snapshot, values))
            if len(selected) == 2:
                break
    finally:
        snapshots.close()

    current = selected[0] if selected else None
    previous = selected[1] if len(selected) == 2 else None
    comparisons = []
    for field in FIELDS:
        old = previous[1][field] if previous else None
        new = current[1][field] if current else None
        status = compare_value(old, new, has_previous=previous is not None) if current else "insufficient_evidence"
        comparisons.append({"field": field, "previous": old, "current": new, "status": status})

    statuses = {field["status"] for field in comparisons}
    outcome = next(status for status in ("changed", "no_previous_snapshot", "insufficient_evidence", "unchanged")
                   if status in statuses)

    def reference(snapshot):
        if snapshot is None:
            return None
        row, _ = snapshot
        return {"evidence_id": row.evidence_id, "retrieved_at": row.retrieved_at}

    return {"status": outcome, "source_label": current[0].source_label if current else None,
            "previous": reference(previous), "current": reference(current), "fields": comparisons}
