
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.entities import CollectionRun
from app.schemas.collection import (
    CollectionHistoryResponse,
    CollectionRequest,
    CollectionResponse,
    CollectionRunHistoryItem,
)
from app.services.collection import (
    CollectionConfigurationError,
    CollectionConnectorDisabledError,
    CollectionConnectorNotFoundError,
    CollectionExecutionError,
    CollectionSourceInactiveError,
    CollectionSourceNotFoundError,
    collect_and_persist_intelligence,
)


router = APIRouter(
    prefix="/collections",
    tags=["Collections"],
)


@router.get(
    "/",
    response_model=CollectionHistoryResponse,
)
def get_collection_history(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    source_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
) -> CollectionHistoryResponse:
    """Return paginated collection history, newest runs first."""

    filters = []

    if source_id is not None:
        filters.append(CollectionRun.source_id == source_id)

    total_statement = select(func.count()).select_from(CollectionRun)

    runs_statement = select(CollectionRun)

    if filters:
        total_statement = total_statement.where(*filters)
        runs_statement = runs_statement.where(*filters)

    total = db.scalar(total_statement) or 0

    runs = db.scalars(
        runs_statement
        .order_by(
            CollectionRun.started_at.desc(),
            CollectionRun.id.desc(),
        )
        .offset(skip)
        .limit(limit)
    ).all()

    history_items = [
        CollectionRunHistoryItem(
            run_id=run.id,
            source_id=run.source_id,
            status=run.status,
            started_at=run.started_at,
            finished_at=run.finished_at,
            records_collected=run.records_collected,
            error_message=run.error_message,
        )
        for run in runs
    ]

    return CollectionHistoryResponse(
        total=total,
        skip=skip,
        limit=limit,
        runs=history_items,
    )


@router.post(
    "/",
    response_model=CollectionResponse,
    status_code=status.HTTP_200_OK,
)
async def create_collection(
    request: CollectionRequest,
    db: Session = Depends(get_db),
) -> CollectionResponse:
    """Execute a source connector and persist its intelligence records."""

    try:
        result = await collect_and_persist_intelligence(
            db=db,
            source_id=request.source_id,
            config=request.config,
        )

    except CollectionSourceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except (
        CollectionSourceInactiveError,
        CollectionConnectorDisabledError,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except CollectionConnectorNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except CollectionConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    except CollectionExecutionError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The connector could not complete collection.",
        ) from exc

    return CollectionResponse(**result)
