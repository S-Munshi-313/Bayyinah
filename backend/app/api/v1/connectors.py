
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.db.session import get_db
from app.models.entities import Connector
from app.schemas.connector import (
    ConnectorCreate,
    ConnectorUpdate,
    ConnectorRead,
)

router = APIRouter(prefix="/connectors", tags=["Connectors"])


@router.get("/", response_model=list[ConnectorRead])
def list_connectors(db: Session = Depends(get_db)):
    return db.query(Connector).order_by(Connector.id).all()


@router.post("/", response_model=ConnectorRead, status_code=201)
def create_connector(
    payload: ConnectorCreate,
    db: Session = Depends(get_db),
):
    connector = Connector(**payload.model_dump())
    db.add(connector)

    try:
        db.commit()
        db.refresh(connector)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A connector with this information may already exist.",
        )

    return connector


@router.get("/{connector_id}", response_model=ConnectorRead)
def get_connector(
    connector_id: int,
    db: Session = Depends(get_db),
):
    connector = db.get(Connector, connector_id)

    if connector is None:
        raise HTTPException(status_code=404, detail="Connector not found")

    return connector


@router.patch("/{connector_id}", response_model=ConnectorRead)
def update_connector(
    connector_id: int,
    payload: ConnectorUpdate,
    db: Session = Depends(get_db),
):
    connector = db.get(Connector, connector_id)

    if connector is None:
        raise HTTPException(status_code=404, detail="Connector not found")

    updates = payload.model_dump(exclude_unset=True)

    for field, value in updates.items():
        setattr(connector, field, value)

    try:
        db.commit()
        db.refresh(connector)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Connector update conflicts with existing data.",
        )

    return connector
