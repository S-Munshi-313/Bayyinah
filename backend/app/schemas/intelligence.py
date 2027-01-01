from datetime import datetime

from pydantic import BaseModel, ConfigDict


class IntelligenceRead(BaseModel):
    id: int
    source_id: int
    external_id: str | None
    title: str
    content: str | None
    source_url: str | None
    content_type: str
    published_at: datetime | None
    collected_at: datetime
    verification_status: str
    tags: list[str]

    model_config = ConfigDict(from_attributes=True)


class IntelligenceListResponse(BaseModel):
    total: int
    skip: int
    limit: int
    items: list[IntelligenceRead]