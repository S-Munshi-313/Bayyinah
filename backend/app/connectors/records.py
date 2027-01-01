from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class IntelligenceRecord(BaseModel):
    """
    Standard format for intelligence collected by Bayyinah connectors.
    """

    model_config = ConfigDict(extra="forbid")

    external_id: str | None = Field(default=None, max_length=200)

    title: str = Field(min_length=1, max_length=500)

    content: str | None = None

    source_url: str | None = Field(default=None, max_length=1000)

    content_type: str = Field(default="general", max_length=50)

    published_at: datetime | None = None

    collected_at: datetime = Field(default_factory=utc_now)

    verification_status: str = Field(default="unverified", max_length=30)

    tags: list[str] = Field(default_factory=list)