from typing import Type

from app.connectors.base import BaseConnector


class ConnectorRegistryError(Exception):
    """Base exception for connector registry errors."""


class ConnectorAlreadyRegisteredError(ConnectorRegistryError):
    """Raised when a connector name is already registered."""


class ConnectorNotFoundError(ConnectorRegistryError):
    """Raised when a requested connector is not registered."""


class InvalidConnectorError(ConnectorRegistryError):
    """Raised when an invalid connector class is registered."""


class ConnectorRegistry:
    """
    Central registry for available Bayyinah connector classes.
    """

    def __init__(self):
        self._connectors: dict[str, Type[BaseConnector]] = {}

    def register(self, connector_class: Type[BaseConnector]) -> None:
        """Register a connector class."""

        if not isinstance(connector_class, type) or not issubclass(
            connector_class, BaseConnector
        ):
            raise InvalidConnectorError(
                "Registered connectors must inherit from BaseConnector."
            )

        if connector_class is BaseConnector:
            raise InvalidConnectorError(
                "BaseConnector itself cannot be registered."
            )

        name = getattr(connector_class, "name", None)

        if not isinstance(name, str) or not name.strip():
            raise InvalidConnectorError(
                "Connector must have a non-empty name."
            )

        if name in self._connectors:
            raise ConnectorAlreadyRegisteredError(
                f"Connector '{name}' is already registered."
            )

        self._connectors[name] = connector_class

    def get(self, name: str) -> Type[BaseConnector]:
        """Retrieve a connector class by its registered name."""

        try:
            return self._connectors[name]
        except KeyError:
            raise ConnectorNotFoundError(
                f"Connector '{name}' is not registered."
            ) from None

    def list_names(self) -> list[str]:
        """Return the names of all registered connectors."""

        return sorted(self._connectors.keys())

# Shared registry used by the Bayyinah application.
connector_registry = ConnectorRegistry()