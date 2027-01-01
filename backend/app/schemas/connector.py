
from pydantic import BaseModel, ConfigDict, Field


class ConnectorCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    description: str | None = None
    enabled: bool = True


class ConnectorUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = None
    enabled: bool | None = None


class ConnectorRead(BaseModel):
    id: int
    name: str
    description: str | None
    enabled: bool

    model_config = ConfigDict(from_attributes=True)
