"""Local operator controls for public NVD advisory synchronization."""

from hashlib import sha256

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.exc import OperationalError

from app.api.v1.investigations import Database, require_local_development, require_local_setup
from app.connectors.nvd import NVDConnector
from app.models.advisory_sync import advisory_revisions, sync_pages
from app.services import advisory_sync
from app.services.advisories import utc_timestamp
from app.services.investigations import InvestigationError

router = APIRouter(
    prefix="/advisory-sync", tags=["Advisory synchronization"],
)


def database_unavailable(db):
    db.rollback()
    return HTTPException(503, "Advisory sync storage is unavailable. Check the local database and Alembic revision.")


@router.get("", dependencies=[Depends(require_local_development)])
def read_status(db: Database):
    try:
        return advisory_sync.status(db)
    except OperationalError as exc:
        raise database_unavailable(db) from exc


@router.post("", dependencies=[Depends(require_local_setup)])
async def advance_sync(db: Database):
    try:
        return await advisory_sync.advance(db, NVDConnector())
    except InvestigationError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc
    except OperationalError as exc:
        raise database_unavailable(db) from exc


@router.get("/revisions", dependencies=[Depends(require_local_development)])
def list_revisions(
    db: Database, cve_id: str | None = Query(default=None, pattern=r"^CVE-[0-9]{4}-[0-9]{4,23}$"),
):
    query = sa.select(
        advisory_revisions.c.id, advisory_revisions.c.cve_id, advisory_revisions.c.status,
        advisory_revisions.c.page_id, advisory_revisions.c.entry_index, advisory_revisions.c.sha256,
        advisory_revisions.c.modified_at, sync_pages.c.retrieved_at,
    ).join(sync_pages)
    if cve_id:
        query = query.where(advisory_revisions.c.cve_id == cve_id)
    try:
        rows = db.execute(query.order_by(
            advisory_revisions.c.modified_at.desc(), advisory_revisions.c.id.desc(),
        ).limit(20)).mappings()
        return [
            dict(row, modified_at=utc_timestamp(row.modified_at).isoformat() + "Z",
                 retrieved_at=utc_timestamp(row.retrieved_at).isoformat() + "Z")
            for row in rows
        ]
    except OperationalError as exc:
        raise database_unavailable(db) from exc


@router.get("/pages/{page_id}", dependencies=[Depends(require_local_development)])
def download_page(page_id: int, db: Database):
    try:
        page = db.execute(sa.select(sync_pages.c.payload, sync_pages.c.sha256).where(
            sync_pages.c.id == page_id,
        )).mappings().one_or_none()
    except OperationalError as exc:
        raise database_unavailable(db) from exc
    if page is None:
        raise HTTPException(404, "NVD response page was not found.")
    if sha256(page.payload).hexdigest() != page.sha256:
        raise HTTPException(409, "Stored NVD response integrity check failed.")
    return Response(page.payload, media_type="application/json", headers={
        "Content-Disposition": f'attachment; filename="nvd-page-{page_id}.json"',
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "no-store",
    })
