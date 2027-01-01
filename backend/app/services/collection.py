from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors.base import (
    ConnectorConfigurationError,
    ConnectorExecutionError,
)
from app.connectors.records import IntelligenceRecord
from app.connectors.registry import (
    ConnectorNotFoundError,
    ConnectorRegistry,
    connector_registry,
)
from app.models.entities import (
    CollectionRun,
    Connector,
    IntelligenceItem,
    Source,
)


class CollectionServiceError(Exception):
    """Base exception for collection service errors."""


class CollectionSourceNotFoundError(CollectionServiceError):
    """Raised when the requested source does not exist."""


class CollectionSourceInactiveError(CollectionServiceError):
    """Raised when the requested source is inactive."""


class CollectionConnectorDisabledError(CollectionServiceError):
    """Raised when the source's connector is disabled."""


class CollectionConnectorNotFoundError(CollectionServiceError):
    """Raised when the connector is unavailable in the registry."""


class CollectionConfigurationError(CollectionServiceError):
    """Raised when connector configuration is invalid."""


class CollectionExecutionError(CollectionServiceError):
    """Raised when connector execution fails."""


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _mark_run_failed(
    db: Session,
    run_id: int,
    error_message: str,
) -> None:
    """Persist failed status without retaining partial record changes."""

    db.rollback()

    failed_run = db.get(CollectionRun, run_id)

    if failed_run is None:
        return

    failed_run.status = "failed"
    failed_run.finished_at = utc_now()
    failed_run.error_message = error_message

    db.add(failed_run)
    db.commit()


async def collect_and_persist_intelligence(
    db: Session,
    source_id: int,
    config: dict[str, Any] | None = None,
    registry: ConnectorRegistry = connector_registry,
) -> dict[str, Any]:
    """Execute a source connector and persist its normalized records."""

    source = db.get(Source, source_id)

    if source is None:
        raise CollectionSourceNotFoundError(
            f"Source with ID {source_id} does not exist."
        )

    if not source.is_active:
        raise CollectionSourceInactiveError(
            f"Source '{source.name}' is inactive."
        )

    if source.connector_id is None:
        raise CollectionConnectorNotFoundError(
            f"Source '{source.name}' has no connector assigned."
        )

    connector_record = db.get(Connector, source.connector_id)

    if connector_record is None:
        raise CollectionConnectorNotFoundError(
            "The source's database connector does not exist."
        )

    if not connector_record.enabled:
        raise CollectionConnectorDisabledError(
            f"Connector '{connector_record.name}' is disabled."
        )

    try:
        connector_class = registry.get(connector_record.name)
    except ConnectorNotFoundError as exc:
        raise CollectionConnectorNotFoundError(
            f"Connector '{connector_record.name}' is not registered."
        ) from exc

    connector = connector_class()

    run = CollectionRun(
        source_id=source.id,
        status="running",
        started_at=utc_now(),
        records_collected=0,
    )

    db.add(run)
    db.commit()
    db.refresh(run)

    run_id = run.id

    try:
        try:
            records = await connector.execute(config)
        except ConnectorConfigurationError as exc:
            _mark_run_failed(db, run_id, str(exc))
            raise CollectionConfigurationError(
                f"Invalid configuration for connector "
                f"'{connector_record.name}'."
            ) from exc
        except ConnectorExecutionError as exc:
            _mark_run_failed(db, run_id, str(exc))
            raise CollectionExecutionError(
                f"Collection failed for connector "
                f"'{connector_record.name}'."
            ) from exc

        created_count = 0
        updated_count = 0

        for record in records:
            existing_item = None

            if record.external_id is not None:
                existing_item = db.scalar(
                    select(IntelligenceItem).where(
                        IntelligenceItem.source_id == source.id,
                        IntelligenceItem.external_id == record.external_id,
                    )
                )

            record_data = record.model_dump()

            if existing_item is None:
                item = IntelligenceItem(
                    source_id=source.id,
                    **record_data,
                )
                db.add(item)
                created_count += 1
            else:
                for field, value in record_data.items():
                    setattr(existing_item, field, value)

                updated_count += 1

        run.status = "completed"
        run.finished_at = utc_now()
        run.records_collected = len(records)
        run.error_message = None

        db.add(run)
        db.commit()

        return {
            "run_id": run_id,
            "source_id": source.id,
            "connector_name": connector_record.name,
            "records_collected": len(records),
            "records_created": created_count,
            "records_updated": updated_count,
            "records": records,
        }

    except (CollectionConfigurationError, CollectionExecutionError):
        raise

    except Exception as exc:
        _mark_run_failed(
            db,
            run_id,
            "Collection persistence failed.",
        )
        raise CollectionExecutionError(
            "Collection could not be completed."
        ) from exc