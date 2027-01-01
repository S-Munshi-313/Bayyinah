import pytest
from pydantic import BaseModel, Field

from app.connectors.base import (
    BaseConnector,
    ConnectorConfig,
    ConnectorConfigurationError,
)
from app.connectors.records import IntelligenceRecord


class ExampleConfig(ConnectorConfig):
    api_key: str = Field(min_length=5)


class ExampleConnector(BaseConnector):
    name = "example"
    description = "Example connector for framework testing"

    config_schema = ExampleConfig

    async def collect(self, config: BaseModel) -> list[IntelligenceRecord]:
        return [
            IntelligenceRecord(
                external_id="example-001",
                title="Example intelligence record",
                content="This is a test record.",
                content_type="general",
            )
        ]


def test_connector_configuration_validation():
    connector = ExampleConnector()

    config = connector.validate_config(
        {"api_key": "test-key-123"}
    )

    assert config.api_key == "test-key-123"


def test_invalid_connector_configuration():
    connector = ExampleConnector()

    with pytest.raises(ConnectorConfigurationError):
        connector.validate_config({"api_key": "abc"})


def test_unknown_configuration_fields_are_rejected():
    connector = ExampleConnector()

    with pytest.raises(ConnectorConfigurationError):
        connector.validate_config(
            {
                "api_key": "test-key-123",
                "unexpected": "value",
            }
        )


def test_connector_collect_returns_standard_records():
    import asyncio

    connector = ExampleConnector()
    config = connector.validate_config(
        {"api_key": "test-key-123"}
    )

    records = asyncio.run(connector.collect(config))

    assert len(records) == 1
    assert isinstance(records[0], IntelligenceRecord)
    assert records[0].external_id == "example-001"


def test_base_connector_cannot_be_instantiated_directly():
    with pytest.raises(TypeError):
        BaseConnector()

import asyncio

def test_execute_connector_successfully():
    connector = ExampleConnector()

    records = asyncio.run(
        connector.execute({"api_key": "test-key-123"})
    )

    assert len(records) == 1
    assert isinstance(records[0], IntelligenceRecord)
    assert records[0].title == "Example intelligence record"


def test_execute_rejects_invalid_configuration():
    connector = ExampleConnector()

    with pytest.raises(ConnectorConfigurationError):
        asyncio.run(
            connector.execute({"api_key": "abc"})
        )


def test_execute_wraps_collection_errors():
    class FailingConnector(BaseConnector):
        name = "failing"
        description = "Connector that fails during collection"

        async def collect(self, config):
            raise RuntimeError("Simulated collection failure")

    connector = FailingConnector()

    from app.connectors.base import ConnectorExecutionError

    with pytest.raises(ConnectorExecutionError):
        asyncio.run(connector.execute())


def test_execute_rejects_invalid_collection_results():
    class InvalidResultConnector(BaseConnector):
        name = "invalid-result"
        description = "Connector returning invalid data"

        async def collect(self, config):
            return ["This is not an IntelligenceRecord"]

    connector = InvalidResultConnector()

    from app.connectors.base import ConnectorExecutionError

    with pytest.raises(ConnectorExecutionError):
        asyncio.run(connector.execute())