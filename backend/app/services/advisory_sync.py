"""Advance the NVD advisory feed by one bounded page per operator request."""

import asyncio
import hashlib
import json
import re
from datetime import datetime, timedelta, timezone

import httpx
import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError

from app.models.advisory_sync import advisory_revisions, sync_pages, sync_state
from app.core.config import settings
from app.models.entities import CollectionRun, Connector, Source
from app.services.advisories import Advisory, utc_timestamp
from app.services.investigations import InvestigationError

PAGE_SIZE = 50
MAX_BYTES = 4 * 1024 * 1024
WINDOW = timedelta(days=1)
OVERLAP = timedelta(minutes=10)
PROVIDER_DELAY = timedelta(minutes=5)
REQUEST_GUARD = timedelta(seconds=30)


def now_utc():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def source_id(db):
    if not settings.nvd_advisory_collection_enabled:
        return None
    return db.scalar(sa.select(Source.id).join(Connector).where(
        Connector.name == "nvd", Connector.enabled.is_(True), Source.is_active.is_(True),
    ).order_by(Source.id).limit(1))


def read_state(db, source):
    return db.execute(sa.select(sync_state).where(
        sync_state.c.source_id == source,
    )).mappings().one_or_none()


def status(db):
    source = source_id(db)
    state = read_state(db, source) or {}
    revisions = advisory_revisions.join(sync_pages)
    count = db.scalar(sa.select(sa.func.count()).select_from(advisory_revisions))
    recent = db.execute(sa.select(
        advisory_revisions.c.cve_id, advisory_revisions.c.status, advisory_revisions.c.sha256,
        advisory_revisions.c.modified_at, advisory_revisions.c.entry_index,
        sync_pages.c.id.label("page_id"), sync_pages.c.retrieved_at,
    ).select_from(revisions).order_by(
        advisory_revisions.c.modified_at.desc(), advisory_revisions.c.id.desc(),
    ).limit(10)).mappings()
    result = {key: state.get(key) for key in (
        "window_start", "window_end", "completed_through", "last_success_at", "retry_at",
    )}
    return {
        **{key: utc_timestamp(value).isoformat() + "Z" if value else None for key, value in result.items()},
        "enabled": source is not None,
        "next_offset": state.get("next_offset", 0),
        "expected_total": state.get("expected_total"),
        "error": state.get("error"),
        "revisions": count,
        "recent": [
            dict(row, modified_at=utc_timestamp(row.modified_at).isoformat() + "Z",
                 retrieved_at=utc_timestamp(row.retrieved_at).isoformat() + "Z")
            for row in recent
        ],
    }


def parse_page(payload, offset, start, end):
    def reject_constant(value):
        raise ValueError("Invalid JSON constant.")

    page = json.loads(payload, parse_constant=reject_constant)
    if not isinstance(page, dict):
        raise ValueError("NVD page must be an object.")
    total = page.get("totalResults")
    entries = page.get("vulnerabilities")
    if (
        type(total) is not int or total < 0 or total > 2_147_483_647
        or type(page.get("startIndex")) is not int or page["startIndex"] != offset
        or not isinstance(entries, list)
        or len(entries) != min(PAGE_SIZE, max(total - offset, 0))
    ):
        raise ValueError("NVD pagination metadata does not match the request.")

    records = []
    seen = set()
    for index, entry in enumerate(entries):
        cve = entry.get("cve") if isinstance(entry, dict) else None
        if not isinstance(cve, dict) or not all(
            isinstance(cve.get(field), str) for field in ("id", "published", "lastModified", "vulnStatus")
        ):
            raise ValueError("NVD advisory is missing required fields.")
        advisory = Advisory.model_validate(cve)
        published = utc_timestamp(advisory.published)
        modified = utc_timestamp(advisory.lastModified)
        if (
            not re.fullmatch(r"CVE-[0-9]{4}-[0-9]{4,23}", advisory.id)
            or advisory.id in seen or modified < published or not start <= modified <= end
        ):
            raise ValueError("NVD advisory identity or timestamps are inconsistent.")
        seen.add(advisory.id)
        canonical = json.dumps(cve, sort_keys=True, separators=(",", ":"), allow_nan=False)
        records.append({
            "cve_id": advisory.id, "sha256": hashlib.sha256(canonical.encode()).hexdigest(),
            "entry_index": index, "published_at": published, "modified_at": modified,
            "status": advisory.vulnStatus,
        })
    return total, records


async def advance(db, connector):
    source = source_id(db)
    if source is None:
        raise InvestigationError(409, "Enable an active NVD source before synchronizing.")
    now = now_utc()
    state = read_state(db, source)
    if state is None:
        try:
            db.execute(sync_state.insert().values(source_id=source, generation=0, next_offset=0))
            db.commit()
        except IntegrityError:
            db.rollback()
        state = read_state(db, source)
    if state["retry_at"] and utc_timestamp(state["retry_at"]) > now:
        raise InvestigationError(429, "Wait for the next permitted NVD request.")

    completed = state["completed_through"]
    latest = (now - PROVIDER_DELAY).replace(microsecond=0)
    if state["window_end"]:
        start = utc_timestamp(state["window_start"])
        end = utc_timestamp(state["window_end"])
    elif completed:
        completed = utc_timestamp(completed)
        if latest < completed + OVERLAP:
            raise InvestigationError(429, "The recent update window is current. Try again later.")
        start = completed - OVERLAP
        end = min(latest, completed + WINDOW)
    else:
        start, end = latest - WINDOW, latest

    offset = state["next_offset"]
    generation = state["generation"] + 1
    run = CollectionRun(source_id=source, status="running", started_at=now, records_collected=0)
    db.add(run)
    db.flush()
    run_id = run.id
    claim = sync_state.update().where(
        sync_state.c.source_id == source, sync_state.c.generation == generation - 1,
    ).values(generation=generation, active_run_id=run_id, window_start=start, window_end=end,
             retry_at=now + REQUEST_GUARD, error=None)
    if db.execute(claim).rowcount != 1:
        db.rollback()
        raise InvestigationError(409, "Another request advanced the NVD checkpoint. Refresh and retry.")
    if state["active_run_id"] is not None:
        db.execute(sa.update(CollectionRun).where(
            CollectionRun.id == state["active_run_id"], CollectionRun.status == "running",
        ).values(status="failed", finished_at=now, error_message="Previous sync was interrupted."))
    db.commit()

    checkpoint = sync_state.update().where(
        sync_state.c.source_id == source, sync_state.c.generation == generation,
    )
    try:
        async with asyncio.timeout(20):
            payload = await connector.fetch_update_page(
                start.replace(tzinfo=timezone.utc), end.replace(tzinfo=timezone.utc),
                offset, PAGE_SIZE, MAX_BYTES,
            )
        retrieved = now_utc()
        total, records = parse_page(payload, offset, start, end)
        changed = state["expected_total"] is not None and total != state["expected_total"]
        done = not changed and offset + len(records) >= total
        progress = {
            "next_offset": 0 if changed or done else offset + len(records),
            "expected_total": None if changed or done else total,
            "error": "NVD result count changed. The next request restarts this window." if changed else None,
            "last_success_at": retrieved,
            "active_run_id": None,
        }
        if done:
            progress.update(window_start=None, window_end=None, completed_through=end)
        if db.execute(checkpoint.values(**progress)).rowcount != 1:
            raise InvestigationError(409, "This sync request expired. Refresh the checkpoint and retry.")

        digest = hashlib.sha256(payload).hexdigest()
        page_id = db.scalar(sa.select(sync_pages.c.id).where(
            sync_pages.c.source_id == source, sync_pages.c.sha256 == digest,
        ))
        if page_id is None:
            page_id = db.execute(sync_pages.insert().values(
                source_id=source, sha256=digest, payload=payload, retrieved_at=retrieved,
                window_start=start, window_end=end, start_offset=offset,
            )).inserted_primary_key[0]
        for record in records:
            exists = db.scalar(sa.select(advisory_revisions.c.id).where(
                advisory_revisions.c.source_id == source,
                advisory_revisions.c.cve_id == record["cve_id"],
                advisory_revisions.c.sha256 == record["sha256"],
            ))
            if exists is None:
                db.execute(advisory_revisions.insert().values(page_id=page_id, source_id=source, **record))
        db.execute(sa.update(CollectionRun).where(CollectionRun.id == run_id).values(
            status="completed", finished_at=retrieved, records_collected=len(records),
        ))
        db.commit()
    except (Exception, asyncio.CancelledError) as exc:
        db.rollback()
        throttled = isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code == 429
        message = (
            "NVD rate limit reached. Try again after the cooldown." if throttled else
            "NVD sync could not save a valid page. Retry this checkpoint."
        )
        failure_time = now_utc()
        failure = {"error": message, "active_run_id": None}
        if throttled:
            failure["retry_at"] = failure_time + timedelta(minutes=1)
        db.execute(checkpoint.values(**failure))
        db.execute(sa.update(CollectionRun).where(
            CollectionRun.id == run_id, CollectionRun.status == "running",
        ).values(
            status="failed", finished_at=failure_time, error_message=message,
        ))
        db.commit()
        if isinstance(exc, (asyncio.CancelledError, InvestigationError)):
            raise
        raise InvestigationError(429 if throttled else 502, message) from exc
    return status(db)
