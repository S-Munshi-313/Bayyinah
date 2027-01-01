import asyncio

import pytest

from app.connectors.base import BaseConnector, ConnectorConfig
from app.connectors.records import IntelligenceRecord
from app.connectors.registry import ConnectorRegistry
from app.models.entities import Connector, Source
from app.services.collection import (
    CollectionConnectorNotFoundError,
    CollectionExecutionError,
    collect_and_persist_intelligence,
)


class DummyConnectorConfig(ConnectorConfig):
    pass


class SuccessfulConnector(BaseConnector):
    name = "test-success"
    description = "Test connector"
    config_schema = DummyConnectorConfig

    async def collect(self, config):
        return [
            IntelligenceRecord(
                external_id="test-001",
                title="Test intelligence record",
                content="Test content",
            )
        ]


class FailingConnector(BaseConnector):
    name = "test-failure"
    description = "Failing test connector"
    config_schema = DummyConnectorConfig

    async def collect(self, config):
        raise ValueError("Simulated connector failure")


def create_registry():
    registry = ConnectorRegistry()
    registry.register(SuccessfulConnector)
    registry.register(FailingConnector)
    return registry


def create_source(db, connector_name):
    connector = Connector(
        name=connector_name,
        description="Test connector",
        enabled=True,
    )

    db.add(connector)
    db.commit()
    db.refresh(connector)

    source = Source(
        name="Test source",
        source_type="test",
        is_active=True,
        connector_id=connector.id,
    )

    db.add(source)
    db.commit()
    db.refresh(source)

    return source


def test_collection_service_returns_records(db):
    registry = create_registry()
    source = create_source(db, "test-success")

    result = asyncio.run(
        collect_and_persist_intelligence(
            db=db,
            source_id=source.id,
            registry=registry,
        )
    )

    assert result["connector_name"] == "test-success"
    assert result["records_collected"] == 1
    assert result["records_created"] == 1
    assert result["records_updated"] == 0

    assert result["records"][0].external_id == "test-001"
    assert result["records"][0].title == "Test intelligence record"


def test_collection_service_rejects_unknown_connector(db):
    registry = ConnectorRegistry()
    source = create_source(db, "unknown")

    with pytest.raises(CollectionConnectorNotFoundError):
        asyncio.run(
            collect_and_persist_intelligence(
                db=db,
                source_id=source.id,
                registry=registry,
            )
        )


def test_collection_service_handles_execution_failure(db):
    registry = create_registry()
    source = create_source(db, "test-failure")

    with pytest.raises(CollectionExecutionError):
        asyncio.run(
            collect_and_persist_intelligence(
                db=db,
                source_id=source.id,
                registry=registry,
            )
        )

    # The failed collection run should remain in the database.
    from app.models.entities import CollectionRun

    runs = db.query(CollectionRun).filter_by(
        source_id=source.id
    ).all()

    assert len(runs) == 1
    assert runs[0].status == "failed"
    assert runs[0].finished_at is not None