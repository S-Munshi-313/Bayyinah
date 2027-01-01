
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.entities import Source, Connector
from app.schemas.source import (
    SourceCreate,
    SourceUpdate,
    SourceRead,
)

router = APIRouter(prefix="/sources", tags=["Sources"])


@router.get("/", response_model=list[SourceRead])
def list_sources(db: Session = Depends(get_db)):
    return db.query(Source).order_by(Source.id).all()


@router.post("/", response_model=SourceRead, status_code=201)
def create_source(
    payload: SourceCreate,
    db: Session = Depends(get_db),
):
    data = payload.model_dump()

    if data["connector_id"] is not None:
        connector = db.get(Connector, data["connector_id"])

        if connector is None:
            raise HTTPException(
                status_code=404,
                detail="Connector not found",
            )

    source = Source(**data)
    db.add(source)
    db.commit()
    db.refresh(source)

    return source


@router.get("/{source_id}", response_model=SourceRead)
def get_source(
    source_id: int,
    db: Session = Depends(get_db),
):
    source = db.get(Source, source_id)

    if source is None:
        raise HTTPException(status_code=404, detail="Source not found")

    return source


@router.patch("/{source_id}", response_model=SourceRead)
def update_source(
    source_id: int,
    payload: SourceUpdate,
    db: Session = Depends(get_db),
):
    source = db.get(Source, source_id)

    if source is None:
        raise HTTPException(status_code=404, detail="Source not found")

    updates = payload.model_dump(exclude_unset=True)

    if "connector_id" in updates and updates["connector_id"] is not None:
        connector = db.get(Connector, updates["connector_id"])

        if connector is None:
            raise HTTPException(
                status_code=404,
                detail="Connector not found",
            )

    for field, value in updates.items():
        setattr(source, field, value)

    db.commit()
    db.refresh(source)

    return source
