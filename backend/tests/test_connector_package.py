from app.connectors import (
    BaseConnector,
    ConnectorRegistry,
    IntelligenceRecord,
    connector_registry,
)

from app.connectors.registry import connector_registry as registry_instance


def test_package_exports_connector_components():
    assert BaseConnector is not None
    assert IntelligenceRecord is not None
    assert ConnectorRegistry is not None


def test_default_registry_is_shared():
    assert connector_registry is registry_instance


def test_default_registry_is_a_connector_registry():
    assert isinstance(connector_registry, ConnectorRegistry)