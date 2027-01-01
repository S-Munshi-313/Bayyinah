
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.connectors.records import IntelligenceRecord


class CollectionRequest(BaseModel):
    """Request to collect intelligence from a configured source."""

    model_config = ConfigDict(extra="forbid")

    source_id: int = Field(gt=0)
    config: dict[str, Any] = Field(default_factory=dict)


class CollectionResponse(BaseModel):
    """Result of a collection run."""

    run_id: int
    source_id: int
    connector_name: str
    records_collected: int
    records_created: int
    records_updated: int
    records: list[IntelligenceRecord]


class CollectionRunHistoryItem(BaseModel):
    """Summary of a previously executed collection run."""

    run_id: int
    source_id: int
    status: str
    started_at: datetime
    finished_at: datetime | None
    records_collected: int
    error_message: str | None


class CollectionHistoryResponse(BaseModel):
    """Paginated collection run history."""

    total: int
    skip: int
    limit: int
    runs: list[CollectionRunHistoryItem]
