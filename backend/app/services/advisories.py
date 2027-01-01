"""Attach an operator-selected public NVD advisory to a scoped investigation."""

from asyncio import CancelledError
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from uuid import UUID

import httpx
import sqlalchemy as sa
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.connectors.nvd import NVDConnector
from app.models.advisories import advisory_observations, investigation_advisory_runs
from app.models.entities import CollectionRun, Connector, Source
from app.models.investigations import evidence
from app.services.investigations import (
    InvestigationError, get_investigation, get_scope, insert_row, lock_investigation, utc_now,
)

SOURCE_KIND = "nvd_advisory"
MIN_REQUEST_INTERVAL = timedelta(seconds=6)


class Advisory(BaseModel):
    id: str
    vulnStatus: str = Field(min_length=1, max_length=100)
    published: datetime
    lastModified: datetime


class AdvisoryEntry(BaseModel):
    cve: Advisory


class AdvisoryResponse(BaseModel):
    vulnerabilities: list[AdvisoryEntry] = Field(max_length=1)


def utc_timestamp(value: datetime) -> datetime:
    if value.tzinfo is None:
        # NVD response timestamps may omit the UTC offset.
        return value
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def advisory_query():
    return sa.select(
        *advisory_observations.c,
        CollectionRun.source_id,
        evidence.c.ingested_at.label("retrieved_at"),
    ).join_from(
        advisory_observations, CollectionRun,
        advisory_observations.c.collection_run_id == CollectionRun.id,
    ).join_from(
        advisory_observations, evidence, advisory_observations.c.evidence_id == evidence.c.id,
    )


def existing_result(db, investigation_id, request_key, source_id, cve_id):
    result = db.execute(advisory_query().where(
        evidence.c.investigation_id == investigation_id,
        evidence.c.source_kind == SOURCE_KIND,
        evidence.c.source_event_key == request_key,
    )).mappings().one_or_none()
    if result is not None and (result["cve_id"] != cve_id or result["source_id"] != source_id):
        raise InvestigationError(409, "Request ID already belongs to a different advisory lookup.")
    return result


async def attach_nvd_advisory(
    db: Session, investigation_id: int, source_id: int, cve_id: str,
    request_id: UUID, max_bytes: int, connector: NVDConnector,
):
    request_key = str(request_id)
    with db.begin():
        lock_investigation(db, investigation_id)
        scope = get_scope(db, investigation_id)
        if scope is None or get_investigation(db, investigation_id)["archived_at"] is not None:
            raise InvestigationError(409, "Confirm scope and keep the investigation active before attaching evidence.")
        previous = existing_result(db, investigation_id, request_key, source_id, cve_id)
        if previous is not None:
            return previous

        source = db.get(Source, source_id)
        if source is None:
            raise InvestigationError(404, "Source not found.")
        configured_connector = db.get(Connector, source.connector_id) if source.connector_id else None
        if not source.is_active or configured_connector is None or not configured_connector.enabled:
            raise InvestigationError(409, "Select an active source with an enabled NVD connector.")
        if configured_connector.name != connector.name:
            raise InvestigationError(422, "The source must use the NVD connector.")

        now = utc_now()
        recent = db.scalar(
            sa.select(CollectionRun.id).join(Source).join(Connector).where(
                Connector.name == connector.name,
                CollectionRun.started_at > now - MIN_REQUEST_INTERVAL,
            ).limit(1)
        )
        if recent is not None:
            raise InvestigationError(429, "Wait six seconds between NVD requests.")

        scope_id = scope["id"]
        run = CollectionRun(source_id=source_id, status="running", started_at=now)
        db.add(run)
        db.flush()
        run_id = run.id
        db.execute(sa.insert(investigation_advisory_runs).values(
            run_id=run_id, investigation_id=investigation_id,
        ))

    try:
        payload = await connector.fetch_advisory_bytes(cve_id, max_bytes)
        retrieved_at = utc_now()
        entries = AdvisoryResponse.model_validate_json(payload).vulnerabilities
        if not entries:
            raise InvestigationError(404, "NVD did not return this advisory.")
        advisory = entries[0].cve
        if advisory.id != cve_id:
            raise InvestigationError(502, "NVD returned a different advisory ID.")
        published_at = utc_timestamp(advisory.published)
        modified_at = utc_timestamp(advisory.lastModified)
        if modified_at < published_at:
            raise InvestigationError(502, "NVD returned inconsistent advisory timestamps.")
    except CancelledError:
        mark_failed(db, run_id, "Advisory retrieval was cancelled.")
        raise
    except (httpx.HTTPError, TimeoutError, ValueError, OverflowError, InvestigationError) as exc:
        if isinstance(exc, InvestigationError):
            error = exc
        elif isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code == 429:
            error = InvestigationError(429, "NVD rate limit reached. Try again later.")
        else:
            error = InvestigationError(502, "NVD did not return a valid, bounded advisory response.")
        mark_failed(db, run_id, str(error))
        raise error from (None if error is exc else exc)

    try:
        with db.begin():
            lock_investigation(db, investigation_id)
            previous = existing_result(db, investigation_id, request_key, source_id, cve_id)
            run = db.get(CollectionRun, run_id)
            run.finished_at = utc_now()
            run.status = "completed"
            if previous is not None:
                return previous

            evidence_id = insert_row(
                db, evidence, investigation_id=investigation_id, scope_id=scope_id,
                source_kind=SOURCE_KIND, source_label="NIST National Vulnerability Database",
                source_event_key=request_key, media_type="application/json",
                payload_bytes=payload, payload_sha256=sha256(payload).hexdigest(),
                ingested_at=retrieved_at, source_event_at=modified_at,
            )
            db.execute(sa.insert(advisory_observations).values(
                evidence_id=evidence_id, investigation_id=investigation_id, collection_run_id=run_id,
                cve_id=cve_id, publication_status=advisory.vulnStatus,
                published_at=published_at, modified_at=modified_at,
            ))
            run.records_collected = 1
            return existing_result(db, investigation_id, request_key, source_id, cve_id)
    except (sa.exc.SQLAlchemyError, InvestigationError):
        mark_failed(db, run_id, "Advisory persistence failed.")
        raise


def mark_failed(db: Session, run_id: int, message: str) -> None:
    with db.begin():
        run = db.get(CollectionRun, run_id)
        if run is None:
            return
        run.status = "failed"
        run.finished_at = utc_now()
        run.error_message = message
