from app.connectors.cisa_kev import CISAKEVConnector
from app.connectors.cert_spotter import CertSpotterConnector, CertSpotterSubdomainConnector
from app.connectors.epss import EPSSConnector
from app.connectors.google_dns import GoogleDNSConnector
from app.connectors.nvd import NVDConnector
from app.connectors.osv import OSVConnector
from app.connectors.github_advisories import GitHubAdvisoriesConnector
from app.connectors.verisign_rdap import VerisignRDAPConnector
from app.connectors.registry import (
    ConnectorRegistry,
    connector_registry,
)


def register_builtin_connectors(
    registry: ConnectorRegistry = connector_registry,
) -> None:
    """Register Bayyinah's built-in connectors."""

    builtins = [
        NVDConnector,
        GoogleDNSConnector,
        VerisignRDAPConnector,
        CertSpotterConnector,
        CertSpotterSubdomainConnector,
        CISAKEVConnector,
        EPSSConnector,
        OSVConnector,
        GitHubAdvisoriesConnector,
    ]

    registered_names = registry.list_names()

    for connector_class in builtins:
        if connector_class.name not in registered_names:
            registry.register(connector_class)
            registered_names.append(connector_class.name)
