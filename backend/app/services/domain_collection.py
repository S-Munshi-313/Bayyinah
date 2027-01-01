"""Run a single approved provider lookup inside an existing investigation scope."""

import asyncio
import json
from datetime import timedelta, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256

import httpx
import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.connectors.domain_records import DomainRecordsConnector
from app.connectors.cert_spotter import CertSpotterConnector, CertSpotterSubdomainConnector
from app.connectors.google_dns import RECORD_TYPES, GoogleDNSConnector
from app.connectors.registry import ConnectorNotFoundError, connector_registry
from app.core.config import settings
from app.models.domain_runs import domain_runs
from app.models.entities import CollectionRun, Connector, Source
from app.models.investigations import entities, evidence, observations, relationships
from app.models.registration import registration_observations
from app.services.investigations import (
    InvestigationError, get_investigation, get_or_create_entity, get_scope,
    insert_row, lock_investigation, utc_now,
)

RUN_WINDOW = timedelta(seconds=30)
START_INTERVAL = timedelta(seconds=6)
SOURCE_TYPE = "domain_records"


def source_enabled(source: str) -> bool:
    if source in {"certificates", "subdomains"}:
        return settings.cert_spotter_collection_enabled
    return settings.rdap_collection_enabled if source == "rdap" else settings.domain_collection_enabled


def configured_connector(source: str = "dns") -> type[DomainRecordsConnector]:
    name = (CertSpotterSubdomainConnector.name if source == "subdomains" else
            CertSpotterConnector.name if source == "certificates" else
            settings.rdap_records_connector if source == "rdap" else settings.domain_records_connector)
    try:
        connector = connector_registry.get(name)
    except ConnectorNotFoundError as exc:
        raise InvestigationError(503, "Domain records source is not configured.") from exc
    if not issubclass(connector, DomainRecordsConnector):
        raise InvestigationError(503, "The configured source does not support domain records.")
    return connector


def find_source(db: Session, connector_name: str):
    connector = db.scalar(sa.select(Connector).where(Connector.name == connector_name))
    if connector is None:
        return None, None
    source = db.scalar(
        sa.select(Source).where(Source.connector_id == connector.id, Source.source_type == SOURCE_TYPE)
        .order_by(Source.id).limit(1)
    )
    return connector, source


def run_summary(
    db: Session, investigation_id: int, request_id: str | None = None, connector_name: str | None = None,
):
    query = sa.select(
        domain_runs.c.run_id, domain_runs.c.evidence_id, domain_runs.c.payload_is_extract,
        CollectionRun.status, CollectionRun.started_at, CollectionRun.finished_at,
        domain_runs.c.retry_not_before,
        CollectionRun.records_collected, CollectionRun.error_message,
        Source.name.label("source_label"), Connector.name.label("connector_name"),
    ).select_from(domain_runs).join(
        CollectionRun, CollectionRun.id == domain_runs.c.run_id,
    ).join(Source, Source.id == CollectionRun.source_id).join(
        Connector, Connector.id == Source.connector_id,
    ).where(
        domain_runs.c.investigation_id == investigation_id,
    )
    if request_id is not None:
        query = query.where(domain_runs.c.request_id == request_id)
    if connector_name is not None:
        query = query.where(Connector.name == connector_name)
    row = db.execute(query.order_by(domain_runs.c.run_id.desc()).limit(1)).mappings().one_or_none()
    if row is None:
        return None
    result = dict(row)
    try:
        connector = connector_registry.get(result["connector_name"])
    except ConnectorNotFoundError:
        connector = None
    result["operation"] = getattr(connector, "operation", "public domain records lookup")
    if result["connector_name"] == GoogleDNSConnector.name:
        result["operation"] = "exact-domain DNS record lookup"
    if result["status"] == "running" and result["started_at"] <= utc_now() - RUN_WINDOW:
        result.update(status="failed", error_message="The collection run expired before completing.")
    elif result["status"] == "completed" and result["records_collected"] == 0:
        result["status"] = "no_records"
    return result


def describe_collection(db: Session, investigation_id: int, provider: str = "dns"):
    investigation = get_investigation(db, investigation_id)
    connector = configured_connector(provider)
    registered, source = find_source(db, connector.name)
    reason = None
    if not source_enabled(provider):
        reason = "This source is disabled on the local server."
    elif not connector.supports_domain(investigation["root_domain"]):
        reason = ("This source supports exact registered .com and .net domains." if provider == "rdap"
                  else "This DNS source does not cover the confirmed domain.")
    elif investigation["archived_at"] is not None or investigation["status"] != "ready":
        reason = "Confirm scope and keep the investigation active before starting collection."
    elif provider == "subdomains" and not (get_scope(db, investigation_id) or {}).get("include_subdomains"):
        reason = "The confirmed scope does not include subdomains."
    elif (registered is not None and not registered.enabled) or (source is not None and not source.is_active):
        reason = "The domain records source is disabled."
    return {
        "available": reason is None,
        "unavailable_reason": reason,
        "source_label": connector.source_label,
        "privacy_url": connector.privacy_url,
        "operation": connector.operation,
        "policy_label": connector.policy_label,
        "root_domain": investigation["root_domain"],
        "latest_run": run_summary(db, investigation_id, connector_name=connector.name),
    }


def _reserve_run(db: Session, investigation_id: int, request_id: str, adapter: DomainRecordsConnector):
    with db.begin():
        lock_investigation(db, investigation_id)
        existing = run_summary(db, investigation_id, request_id)
        if existing is not None:
            if existing["connector_name"] != adapter.name:
                raise InvestigationError(409, "This request already belongs to another source.")
            return existing, None, None
        investigation = get_investigation(db, investigation_id)
        scope = get_scope(db, investigation_id)
        if scope is None or investigation["status"] != "ready" or investigation["archived_at"] is not None:
            raise InvestigationError(409, "An active investigation with confirmed scope is required.")
        if isinstance(adapter, CertSpotterSubdomainConnector) and not scope["include_subdomains"]:
            raise InvestigationError(409, "The confirmed scope does not include subdomains.")

        if not adapter.supports_domain(investigation["root_domain"]):
            raise InvestigationError(422, "This source requires an exact registered .com or .net domain.")

        connector, source = find_source(db, adapter.name)
        if connector is None:
            connector = Connector(name=adapter.name, description=adapter.description)
            db.add(connector)
            db.flush()
        if not connector.enabled or (source is not None and not source.is_active):
            raise InvestigationError(409, "The domain records source is disabled.")
        if source is None:
            source = Source(name=adapter.source_label, source_type=SOURCE_TYPE, connector_id=connector.id)
            db.add(source)
            db.flush()

        now = utc_now()
        latest = db.execute(sa.select(CollectionRun.id, CollectionRun.started_at, CollectionRun.status, domain_runs.c.retry_not_before)
                            .join(domain_runs, domain_runs.c.run_id == CollectionRun.id)
                            .join(Source, Source.id == CollectionRun.source_id)
                            .join(Connector, Connector.id == Source.connector_id)
                            .where(Connector.name.in_([CertSpotterConnector.name, CertSpotterSubdomainConnector.name])
                                   if isinstance(adapter, CertSpotterConnector) else Connector.id == connector.id)
                            .order_by(CollectionRun.id.desc()).limit(1)).one_or_none()
        if latest is not None:
            age = now - latest.started_at
            if (
                age < START_INTERVAL or (latest.status == "running" and age < RUN_WINDOW)
                or (latest.retry_not_before is not None and latest.retry_not_before > now)
            ):
                raise InvestigationError(429, "The source is busy. Wait before starting another run.")
            if latest.status == "running":
                expired = db.get(CollectionRun, latest.id)
                expired.status = "failed"
                expired.finished_at = now
                expired.error_message = "The collection run expired before completing."

        run = CollectionRun(source_id=source.id, status="running", started_at=now, records_collected=0)
        db.add(run)
        db.flush()
        db.execute(sa.insert(domain_runs).values(run_id=run.id, investigation_id=investigation_id,
                                                request_id=request_id))
        return run.id, investigation["root_domain"], scope["id"]


def _retry_after(value: str | None, now):
    try:
        if value and value.isdecimal():
            return now + max(timedelta(seconds=60), timedelta(seconds=int(value)))
        if value:
            date = parsedate_to_datetime(value)
            if date.tzinfo is not None:
                return max(now + timedelta(seconds=60),
                           date.astimezone(timezone.utc).replace(tzinfo=None))
    except (ValueError, OverflowError):
        pass
    return now + timedelta(seconds=60)


def _mark_failed(db: Session, run_id: int, message: str, retry_not_before=None):
    with db.begin():
        run = db.get(CollectionRun, run_id)
        if run is None:
            return
        run.status = "failed"
        run.error_message = message
        run.finished_at = utc_now()
        if retry_not_before is not None:
            db.execute(sa.update(domain_runs).where(domain_runs.c.run_id == run_id)
                       .values(retry_not_before=retry_not_before))


def _save_response(db, investigation_id, run_id, scope_id, domain, adapter, result, received):
    with db.begin():
        lock_investigation(db, investigation_id)
        stored = insert_row(
            db, evidence, investigation_id=investigation_id, scope_id=scope_id,
            source_kind=SOURCE_TYPE, source_label=adapter.source_label, source_event_key=str(run_id),
            media_type="application/json", payload_bytes=result.payload,
            payload_sha256=sha256(result.payload).hexdigest(), ingested_at=received, source_event_at=received,
        )
        db.execute(sa.update(domain_runs).where(domain_runs.c.run_id == run_id)
                   .values(evidence_id=stored, payload_is_extract=result.is_extract))
        if result.observations:
            subject = get_or_create_entity(db, investigation_id, "domain", domain)
            for observation in result.observations:
                related = get_or_create_entity(db, investigation_id, observation.object_kind, observation.object_domain)
                observation_id = insert_row(
                    db, observations, investigation_id=investigation_id, evidence_id=stored,
                    subject_entity_id=subject, object_entity_id=related,
                    predicate=observation.predicate, evidence_locator=observation.locator,
                    extractor_version=1, observed_at=received,
                )
                insert_row(
                    db, relationships, investigation_id=investigation_id,
                    source_observation_id=observation_id, relationship_type=observation.predicate,
                    rule_version=1,
                )
        if result.registration:
            db.execute(sa.insert(registration_observations), [
                {"investigation_id": investigation_id, "evidence_id": stored, "field": item.field,
                 "value": item.value, "evidence_locator": item.locator, "observed_at": received}
                for item in result.registration
            ])
        run = db.get(CollectionRun, run_id)
        run.status = "completed"
        run.finished_at = utc_now()
        run.records_collected = (result.record_count if result.record_count is not None else
                                 len(result.observations) + len(result.registration))


async def start_domain_collection(
    db: Session, investigation_id: int, request_id: str, adapter: DomainRecordsConnector, provider: str = "dns",
):
    if not source_enabled(provider):
        raise InvestigationError(404, "Domain collection is disabled on this local server.")
    reserved, domain, scope_id = _reserve_run(db, investigation_id, request_id, adapter)
    if domain is None:
        return reserved

    try:
        result = await adapter.collect_domain(domain, settings.evidence_max_bytes)
        _save_response(db, investigation_id, reserved, scope_id, domain, adapter, result, utc_now())
    except asyncio.CancelledError:
        _mark_failed(db, reserved, "Domain collection was cancelled.")
        raise
    except (TimeoutError, httpx.TimeoutException):
        _mark_failed(db, reserved, "The public records lookup timed out.")
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 429:
            _mark_failed(db, reserved, "The source is rate limiting requests. Try again later.",
                         _retry_after(exc.response.headers.get("retry-after"), utc_now()))
        else:
            _mark_failed(db, reserved, "The source returned an unsuccessful response.")
    except (ValueError, RecursionError, httpx.HTTPError):
        _mark_failed(db, reserved, "The source response was unavailable or could not be accepted.")
    except sa.exc.SQLAlchemyError:
        _mark_failed(db, reserved, "The evidence could not be saved.")
        raise
    with db.begin():
        return run_summary(db, investigation_id, request_id)


def compare_nameserver_snapshots(db: Session, investigation_id: int):
    query = (
        sa.select(domain_runs.c.evidence_id, evidence.c.ingested_at, Source.id.label("source_id"),
                  Source.name.label("source_label"))
        .select_from(domain_runs)
        .join(CollectionRun, CollectionRun.id == domain_runs.c.run_id)
        .join(Source, Source.id == CollectionRun.source_id)
        .join(evidence, evidence.c.id == domain_runs.c.evidence_id)
        .where(
            domain_runs.c.investigation_id == investigation_id,
            CollectionRun.status == "completed",
            sa.exists().where(
                observations.c.evidence_id == evidence.c.id,
                observations.c.predicate == "has_nameserver",
            ),
        )
        .order_by(evidence.c.ingested_at.desc(), domain_runs.c.run_id.desc())
        .limit(1)
    )
    current = db.execute(query).mappings().one_or_none()
    if current is None:
        return None
    previous = db.execute(query.where(
        Source.id == current["source_id"], evidence.c.id != current["evidence_id"],
    )).mappings().one_or_none()
    if previous is None:
        return None

    def nameservers(evidence_id):
        return set(db.scalars(
            sa.select(entities.c.canonical_value)
            .join_from(observations, entities, entities.c.id == observations.c.object_entity_id)
            .where(observations.c.evidence_id == evidence_id, observations.c.predicate == "has_nameserver")
        ))

    old = nameservers(previous["evidence_id"])
    new = nameservers(current["evidence_id"])
    return {
        "source_label": current["source_label"],
        "previous": {"evidence_id": previous["evidence_id"], "retrieved_at": previous["ingested_at"]},
        "current": {"evidence_id": current["evidence_id"], "retrieved_at": current["ingested_at"]},
        "added": sorted(new - old),
        "removed": sorted(old - new),
    }


def evidence_collection_detail(db: Session, evidence_id: int):
    return db.execute(sa.select(
        domain_runs.c.run_id, domain_runs.c.payload_is_extract, CollectionRun.source_id,
    ).join(CollectionRun, CollectionRun.id == domain_runs.c.run_id)
       .where(domain_runs.c.evidence_id == evidence_id)).mappings().one_or_none()


def dns_summary(db: Session, investigation_id: int, domain: str):
    """Latest saved resolver response per type, including negative answers."""
    query = sa.select(evidence.c.id, evidence.c.source_label, evidence.c.ingested_at,
                      evidence.c.payload_bytes, evidence.c.payload_sha256).select_from(domain_runs).join(
        CollectionRun, CollectionRun.id == domain_runs.c.run_id,
    ).join(Source, Source.id == CollectionRun.source_id).join(
        Connector, Connector.id == Source.connector_id,
    ).join(evidence, sa.and_(evidence.c.id == domain_runs.c.evidence_id,
                            evidence.c.investigation_id == domain_runs.c.investigation_id)).where(
        domain_runs.c.investigation_id == investigation_id, CollectionRun.status == "completed",
        Connector.name == GoogleDNSConnector.name,
    ).order_by(evidence.c.ingested_at.desc(), domain_runs.c.run_id.desc())
    by_code = {code: kind for kind, code in RECORD_TYPES.items()}
    latest = {}
    with db.execute(query.execution_options(yield_per=16)) as rows:
        for row in rows:
            if sha256(row.payload_bytes).hexdigest() != row.payload_sha256:
                continue
            try:
                payload = json.loads(row.payload_bytes)
                question = payload["Question"][0]
                if question["name"].rstrip(".").lower() != domain:
                    continue
                kind = by_code.get(question["type"])
                if not kind or kind in latest:
                    continue
                answers = [{"value": item["data"], "ttl": item["TTL"], "locator": f"/Answer/{index}"}
                           for index, item in enumerate(payload.get("Answer", []))]
                latest[kind] = {
                    "status": "name_not_found" if payload["Status"] == 3 else "observed" if answers else "no_records",
                    "answers": answers, "evidence_id": row.id, "source": row.source_label,
                    "retrieved_at": row.ingested_at.replace(tzinfo=timezone.utc),
                }
            except (ValueError, TypeError, AttributeError, KeyError, IndexError, RecursionError):
                continue
            if len(latest) == len(RECORD_TYPES):
                break
    return [{"record_type": kind, **latest.get(kind, {"status": "no_saved_result", "answers": []})}
            for kind in RECORD_TYPES]
