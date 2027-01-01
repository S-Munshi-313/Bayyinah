
from pydantic import BaseModel, ConfigDict, Field


class SourceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    source_type: str = Field(min_length=2, max_length=50)
    base_url: str | None = None
    description: str | None = None
    is_active: bool = True
    connector_id: int | None = None


class SourceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    source_type: str | None = Field(default=None, min_length=2, max_length=50)
    base_url: str | None = None
    description: str | None = None
    is_active: bool | None = None
    connector_id: int | None = None


class SourceRead(BaseModel):
    id: int
    name: str
    source_type: str
    base_url: str | None
    description: str | None
    is_active: bool
    connector_id: int | None

    model_config = ConfigDict(from_attributes=True)
