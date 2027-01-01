from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.entities import IntelligenceItem
from app.schemas.intelligence import (
    IntelligenceRead,
    IntelligenceListResponse,
)

router = APIRouter(prefix="/intelligence", tags=["Intelligence"])


@router.get("/", response_model=IntelligenceListResponse)
def list_intelligence(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    source_id: int | None = Query(default=None, gt=0),
    content_type: str | None = Query(default=None, min_length=1),
    verification_status: str | None = Query(default=None, min_length=1),
    q: str | None = Query(default=None, min_length=1, max_length=200),
    db: Session = Depends(get_db),
):
    query = db.query(IntelligenceItem)

    if source_id is not None:
        query = query.filter(
            IntelligenceItem.source_id == source_id
        )

    if content_type is not None:
        query = query.filter(
            IntelligenceItem.content_type == content_type
        )

    if verification_status is not None:
        query = query.filter(
            IntelligenceItem.verification_status == verification_status
        )

    if q is not None:
        search_term = f"%{q.strip()}%"
        query = query.filter(
            IntelligenceItem.title.ilike(search_term)
            | IntelligenceItem.content.ilike(search_term)
        )

    total = query.count()

    items = (
        query
        .order_by(
            IntelligenceItem.collected_at.desc(),
            IntelligenceItem.id.desc(),
        )
        .offset(skip)
        .limit(limit)
        .all()
    )

    return IntelligenceListResponse(
        total=total,
        skip=skip,
        limit=limit,
        items=items,
    )


@router.get("/{item_id}", response_model=IntelligenceRead)
def get_intelligence(
    item_id: int,
    db: Session = Depends(get_db),
):
    item = db.get(IntelligenceItem, item_id)

    if item is None:
        raise HTTPException(
            status_code=404,
            detail="Intelligence item not found",
        )

    return item