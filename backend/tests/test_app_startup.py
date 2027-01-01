from app.connectors.nvd import NVDConnector
from app.connectors.registry import connector_registry
from app.main import app


def test_application_registers_nvd_connector():
    assert "nvd" in connector_registry.list_names()


def test_application_registry_contains_nvd_class():
    assert connector_registry.get("nvd") is NVDConnector


def test_application_is_created():
    assert app is not None