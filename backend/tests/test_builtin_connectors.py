from app.connectors.builtin import register_builtin_connectors
from app.connectors.nvd import NVDConnector
from app.connectors.registry import ConnectorRegistry
from app.connectors.osv import OSVConnector
from app.connectors.github_advisories import GitHubAdvisoriesConnector


def test_register_builtin_connectors():
    registry = ConnectorRegistry()

    register_builtin_connectors(registry)

    assert "nvd" in registry.list_names()


def test_builtin_registry_returns_nvd_connector():
    registry = ConnectorRegistry()

    register_builtin_connectors(registry)

    connector_class = registry.get("nvd")

    assert connector_class is NVDConnector


def test_builtin_registration_is_idempotent():
    registry = ConnectorRegistry()

    register_builtin_connectors(registry)
    register_builtin_connectors(registry)


def test_builtin_registry_returns_epss_connector():
    registry = ConnectorRegistry()
    register_builtin_connectors(registry)

    connector = registry.get("epss")

    assert connector.name == "epss"

def test_osv_connector_is_registered():
    registry = ConnectorRegistry()

    register_builtin_connectors(registry)

    assert registry.get("osv") is OSVConnector

def test_github_advisories_connector_is_registered():
    registry = ConnectorRegistry()

    register_builtin_connectors(registry)

    assert (
        registry.get("github_advisories")
        is GitHubAdvisoriesConnector
    )


    assert registry.list_names() == ["cert_spotter", "cert_spotter_subdomains", "cisa_kev", "epss", "github_advisories", "google_dns", "nvd", "osv", "verisign_rdap"]
