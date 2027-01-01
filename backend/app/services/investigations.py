"""Offline scope confirmation, evidence ingestion, and deterministic derivation."""

import re
from datetime import datetime, timezone
from hashlib import sha256
from ipaddress import ip_address
from typing import Annotated

import sqlalchemy as sa
from pydantic import BaseModel, ConfigDict, Field

from app.models.investigations import (
    deleted_investigation_ids, entities, evidence, finding_relationships, findings, investigations,
    observations, relationships, scopes,
)
from app.models.desk import cases

DEMO_DOMAIN = "bayyinah-demo.test"
DEMO_OPERATOR = "Bayyinah synthetic demo"
DEMO_REFERENCE = "Bundled fictional DNS and software inventory fixtures"

FIXTURES = {
    "demo-dns-first": b'{"domain":"app.bayyinah-demo.test","address":"192.0.2.10","observed_at":"2026-01-01T00:00:00Z"}',
    "demo-dns-second": b'{"domain":"app.bayyinah-demo.test","address":"192.0.2.20","observed_at":"2026-01-02T00:00:00Z"}',
    "dns-first": b'{"domain":"app.example.test","address":"192.0.2.10","observed_at":"2026-01-01T00:00:00Z"}',
    "dns-second": b'{"domain":"app.example.test","address":"192.0.2.20","observed_at":"2026-01-02T00:00:00Z"}',
}

DOMAIN_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


class InvestigationError(Exception):
    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code


class Snapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")

    domain: Annotated[str, Field(max_length=254)]
    address: Annotated[str, Field(max_length=45)]
    observed_at: datetime


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def canonical_domain(value: str) -> str:
    try:
        domain = value.removesuffix(".").encode("idna").decode("ascii").lower()
    except UnicodeError as exc:
        raise ValueError("Invalid domain name.") from exc
    labels = domain.split(".")
    if len(domain) > 253 or len(labels) < 2 or not all(map(DOMAIN_LABEL.fullmatch, labels)):
        raise ValueError("Invalid domain name.")
    if labels[-1].isdigit():
        raise ValueError("Expected a domain name.")
    return domain


def domain_in_scope(domain: str, root: str, include_subdomains: bool) -> bool:
    return domain == root or (include_subdomains and domain.endswith("." + root))


def insert_row(db, table, **values):
    return db.execute(sa.insert(table).values(**values).returning(table.c.id)).scalar_one()


def create_draft(db, domain):
    # Serialize ID allocation with retirement. A deleted ID must never identify another case.
    db.execute(sa.update(investigations).where(sa.false()).values(status="draft"))
    greatest_current = db.scalar(sa.select(sa.func.max(investigations.c.id))) or 0
    greatest_deleted = db.scalar(sa.select(sa.func.max(deleted_investigation_ids.c.id))) or 0
    stamp = utc_now()
    row = insert_row(db, investigations, id=max(greatest_current, greatest_deleted) + 1,
                     root_domain=domain, status="draft", created_at=stamp)
    case_time = stamp.isoformat() + "Z"
    db.execute(cases.insert().values(id=f"domain-{row}", domain_id=row, title=domain,
                                     objective="", conclusion="", demo=False, archived=False,
                                     created=case_time, updated=case_time, revision=0, camera={}))
    return row


def get_investigation(db, investigation_id):
    row = db.execute(sa.select(investigations).where(
        investigations.c.id == investigation_id,
    )).mappings().one_or_none()
    if row is None:
        raise InvestigationError(404, "Investigation not found.")
    return row


def get_scope(db, investigation_id):
    return db.execute(sa.select(scopes).where(
        scopes.c.investigation_id == investigation_id,
    )).mappings().one_or_none()


def synthetic_demo_condition():
    return sa.and_(
        investigations.c.root_domain == DEMO_DOMAIN,
        sa.exists(sa.select(scopes.c.id).where(
            scopes.c.investigation_id == investigations.c.id,
            scopes.c.operator_label == DEMO_OPERATOR,
            scopes.c.authorization_reference == DEMO_REFERENCE,
        )),
    )


def lock_investigation(db, investigation_id):
    # Take the write lock before reading any rows used to decide what to insert.
    result = db.execute(sa.update(investigations).where(
        investigations.c.id == investigation_id,
    ).values(status=investigations.c.status))
    if result.rowcount == 0:
        raise InvestigationError(404, "Investigation not found.")


def set_archive_status(db, investigation_id, archived):
    lock_investigation(db, investigation_id)
    investigation = get_investigation(db, investigation_id)
    if investigation["status"] != "ready" or get_scope(db, investigation_id) is None:
        raise InvestigationError(409, "Confirm the investigation scope before archiving.")
    if (investigation["archived_at"] is not None) == archived:
        return

    db.execute(sa.update(investigations).where(
        investigations.c.id == investigation_id,
    ).values(archived_at=utc_now() if archived else None))
    db.execute(cases.update().where(cases.c.domain_id == investigation_id, cases.c.archived != archived)
               .values(archived=archived, revision=cases.c.revision + 1))


def delete_draft(db, investigation_id, if_match):
    # Share the write lock with scope confirmation so eligibility cannot change mid-delete.
    lock_investigation(db, investigation_id)
    investigation = get_investigation(db, investigation_id)
    has_evidence = db.scalar(sa.select(sa.exists().where(
        evidence.c.investigation_id == investigation_id,
    )))
    if investigation["status"] != "draft" or get_scope(db, investigation_id) is not None or has_evidence:
        raise InvestigationError(409, "Only unconfirmed drafts without evidence can be deleted.")
    # Reject a confirmation issued for a different version of the draft.
    created = investigation["created_at"].replace(tzinfo=timezone.utc).isoformat()
    if if_match != f'"{created}"':
        raise InvestigationError(412, "The draft changed. Refresh the investigation list.")
    db.execute(sa.insert(deleted_investigation_ids).values(id=investigation_id))
    db.execute(sa.delete(cases).where(cases.c.domain_id == investigation_id,
                                     cases.c.revision == 0))
    db.execute(sa.delete(investigations).where(investigations.c.id == investigation_id))


def confirm_scope(db, investigation_id, confirmation):
    lock_investigation(db, investigation_id)
    scope = get_scope(db, investigation_id)
    if scope is not None:
        if any(scope[key] != value for key, value in confirmation.items()):
            raise InvestigationError(409, "Scope is already confirmed.")
        return scope

    insert_row(db, scopes, investigation_id=investigation_id,
               confirmed_at=utc_now(), **confirmation)
    db.execute(sa.update(investigations).where(
        investigations.c.id == investigation_id,
    ).values(status="ready"))
    return get_scope(db, investigation_id)


def get_or_create_entity(db, investigation_id, kind, value):
    entity_id = db.scalar(sa.select(entities.c.id).where(
        entities.c.investigation_id == investigation_id,
        entities.c.kind == kind,
        entities.c.canonical_value == value,
    ))
    if entity_id is not None:
        return entity_id
    return insert_row(db, entities, investigation_id=investigation_id,
                      kind=kind, canonical_value=value)


def record_address_findings(db, investigation_id, subject_id, object_id, observed_at, relationship_id):
    previous_or_later = db.execute(
        sa.select(relationships.c.id, observations.c.observed_at)
        .join_from(relationships, observations, relationships.c.source_observation_id == observations.c.id)
        .where(
            observations.c.investigation_id == investigation_id,
            observations.c.subject_entity_id == subject_id,
            observations.c.object_entity_id != object_id,
            observations.c.predicate == "resolves_to",
            observations.c.observed_at != observed_at,
            relationships.c.relationship_type == "resolves_to",
            relationships.c.rule_version == 1,
        )
    )
    for other_id, other_time in previous_or_later:
        earlier, later = (other_id, relationship_id) if other_time < observed_at else (relationship_id, other_id)
        fingerprint = sha256(f"{earlier}:{later}".encode("ascii")).hexdigest()
        finding_id = insert_row(
            db, findings, investigation_id=investigation_id,
            rule_key="different_observed_address", rule_version=1, input_fingerprint=fingerprint,
            title="Observed address differed between snapshots",
            verification_status="rule_verified",
            verification_reason="Two time-ordered snapshots show different addresses for the same domain.",
            created_at=utc_now(),
        )
        db.execute(sa.insert(finding_relationships), [
            dict(investigation_id=investigation_id, finding_id=finding_id, relationship_id=support_id)
            for support_id in (earlier, later)
        ])


def ingestion_result(db, evidence_id):
    observation_id, relationship_id = db.execute(
        sa.select(observations.c.id, relationships.c.id)
        .join_from(observations, relationships, observations.c.id == relationships.c.source_observation_id)
        .where(
            observations.c.evidence_id == evidence_id,
            observations.c.extractor_version == 1,
            relationships.c.relationship_type == "resolves_to",
            relationships.c.rule_version == 1,
        )
    ).one()
    return dict(evidence_id=evidence_id, observation_id=observation_id, relationship_id=relationship_id)


def ingest_fixture(db, investigation_id, fixture_key, max_bytes):
    payload = FIXTURES.get(fixture_key)
    if payload is None:
        raise InvestigationError(404, "Fixture not found.")
    if not 0 < len(payload) <= max_bytes:
        raise InvestigationError(413, "Fixture exceeds the configured evidence limit or is empty.")

    try:
        snapshot = Snapshot.model_validate_json(payload)
        domain = canonical_domain(snapshot.domain)
        address = str(ip_address(snapshot.address))
        if "%" in address or snapshot.observed_at.utcoffset() is None:
            raise ValueError("Expected an unscoped IP address and UTC-compatible timestamp.")
        observed_at = snapshot.observed_at.astimezone(timezone.utc).replace(tzinfo=None)
    except (ValueError, OverflowError) as exc:
        raise InvestigationError(422, "Invalid synthetic snapshot.") from exc

    lock_investigation(db, investigation_id)
    investigation = get_investigation(db, investigation_id)
    scope = get_scope(db, investigation_id)
    if scope is None:
        raise InvestigationError(409, "Confirm scope before ingesting evidence.")
    root = investigation["root_domain"]
    if not domain_in_scope(domain, root, scope["include_subdomains"]):
        raise InvestigationError(422, "Fixture domain is outside the confirmed scope.")

    digest = sha256(payload).hexdigest()
    existing = db.execute(sa.select(evidence.c.id, evidence.c.payload_sha256).where(
        evidence.c.investigation_id == investigation_id,
        evidence.c.source_kind == "synthetic_fixture",
        evidence.c.source_event_key == fixture_key,
    )).one_or_none()
    if existing is not None:
        if existing.payload_sha256 != digest:
            raise InvestigationError(409, "Fixture key already has different evidence.")
        return ingestion_result(db, existing.id)

    evidence_id = insert_row(
        db, evidence, investigation_id=investigation_id, scope_id=scope["id"],
        source_kind="synthetic_fixture", source_label="Bundled DNS snapshots",
        source_event_key=fixture_key, media_type="application/json",
        payload_bytes=payload, payload_sha256=digest, ingested_at=utc_now(),
        source_event_at=observed_at,
    )
    subject_id = get_or_create_entity(db, investigation_id, "domain", domain)
    object_id = get_or_create_entity(db, investigation_id, "ip_address", address)
    observation_id = insert_row(
        db, observations, investigation_id=investigation_id, evidence_id=evidence_id,
        subject_entity_id=subject_id, object_entity_id=object_id, predicate="resolves_to",
        evidence_locator="/address", extractor_version=1, observed_at=observed_at,
    )
    relationship_id = insert_row(
        db, relationships, investigation_id=investigation_id,
        source_observation_id=observation_id, relationship_type="resolves_to", rule_version=1,
    )
    record_address_findings(db, investigation_id, subject_id, object_id, observed_at, relationship_id)
    return ingestion_result(db, evidence_id)
