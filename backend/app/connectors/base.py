import logging
logger = logging.getLogger(__name__)


from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel, ConfigDict, ValidationError

from app.connectors.records import IntelligenceRecord


class ConnectorConfig(BaseModel):
    """Base configuration model for connectors."""

    model_config = ConfigDict(extra="forbid")


class ConnectorConfigurationError(Exception):
    """Raised when a connector's configuration is invalid."""


class ConnectorExecutionError(Exception):
    """Raised when connector execution fails."""


class BaseConnector(ABC):
    """
    Common interface that all Bayyinah connectors must implement.
    """

    name: str
    description: str

    config_schema: type[BaseModel] = ConnectorConfig

    def validate_config(
        self,
        config: dict[str, Any] | None = None,
    ) -> BaseModel:
        """Validate raw configuration using the connector's config schema."""

        try:
            return self.config_schema.model_validate(config or {})
        except ValidationError as exc:
            raise ConnectorConfigurationError(
                f"Invalid configuration for connector '{self.name}'."
            ) from exc

    @abstractmethod
    async def collect(
        self,
        config: BaseModel,
    ) -> list[IntelligenceRecord]:
        """Collect intelligence and return standardized records."""

        raise NotImplementedError

    async def execute(
        self,
        config: dict[str, Any] | None = None,
    ) -> list[IntelligenceRecord]:
        """
        Validate configuration and execute the collection process.
        """

        validated_config = self.validate_config(config)

        try:
            records = await self.collect(validated_config)

            if not isinstance(records, list):
                raise TypeError(
                    "Connector collect() must return a list."
                )

            if not all(
                isinstance(record, IntelligenceRecord)
                for record in records
            ):
                raise TypeError(
                    "Connector returned an invalid intelligence record."
                )

            return records

        except Exception as exc:
            logger.exception(
                "Connector '%s' execution failed.",
                self.name,
            )
            raise ConnectorExecutionError(
                f"Execution failed for connector '{self.name}'."
            ) from exc