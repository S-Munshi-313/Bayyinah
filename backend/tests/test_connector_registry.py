import asyncio
import pytest

from pydantic import BaseModel
from app.connectors.base import BaseConnector
from app.connectors.records import IntelligenceRecord
from app.connectors.registry import (
    ConnectorAlreadyRegisteredError,
    ConnectorNotFoundError,
    ConnectorRegistry,
    InvalidConnectorError,
)


class ExampleConnector(BaseConnector):
    name = "example"
    description = "Example connector"

    async def collect(self, config):
        return [
            IntelligenceRecord(title="Example record")
        ]


class AnotherConnector(BaseConnector):
    name = "another"
    description = "Another example connector"

    async def collect(self, config):
        return []


def test_register_and_retrieve_connector():
    registry = ConnectorRegistry()

    registry.register(ExampleConnector)

    assert registry.get("example") is ExampleConnector


def test_duplicate_registration_is_rejected():
    registry = ConnectorRegistry()

    registry.register(ExampleConnector)

    with pytest.raises(ConnectorAlreadyRegisteredError):
        registry.register(ExampleConnector)


def test_unregistered_connector_raises_error():
    registry = ConnectorRegistry()

    with pytest.raises(ConnectorNotFoundError):
        registry.get("missing")


def test_invalid_class_is_rejected():
    registry = ConnectorRegistry()

    class NotAConnector:
        name = "invalid"

    with pytest.raises(InvalidConnectorError):
        registry.register(NotAConnector)


def test_list_registered_connectors():
    registry = ConnectorRegistry()

    registry.register(ExampleConnector)
    registry.register(AnotherConnector)

    assert registry.list_names() == ["another", "example"]


def test_base_connector_cannot_be_registered():
    registry = ConnectorRegistry()

    with pytest.raises(InvalidConnectorError):
        registry.register(BaseConnector)

def test_registry_connector_integration():
    registry = ConnectorRegistry()

    registry.register(ExampleConnector)

    connector_class = registry.get("example")
    connector = connector_class()

    config = connector.validate_config()

    records = asyncio.run(connector.collect(config))

    assert len(records) == 1
    assert isinstance(records[0], IntelligenceRecord)
    assert records[0].title == "Example record"