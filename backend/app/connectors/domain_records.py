"""Connector contract for scoped registration and DNS evidence."""

import asyncio

import httpx

from abc import abstractmethod
from dataclasses import dataclass

from app.connectors.base import BaseConnector, ConnectorConfigurationError


@dataclass(frozen=True)
class DomainObservation:
    predicate: str
    object_domain: str
    locator: str
    object_kind: str = "domain"


@dataclass(frozen=True)
class RegistrationObservation:
    field: str
    value: str
    locator: str


@dataclass(frozen=True)
class DomainResponse:
    payload: bytes
    observations: tuple[DomainObservation, ...]
    is_extract: bool = False
    registration: tuple[RegistrationObservation, ...] = ()
    record_count: int | None = None


class DomainRecordsConnector(BaseConnector):
    source_label: str
    privacy_url: str
    operation = "nameserver lookup"
    policy_label = "Provider privacy policy"

    @classmethod
    def supports_domain(cls, domain: str) -> bool:
        return True

    async def collect(self, config):
        raise ConnectorConfigurationError("Start domain collection through a scoped investigation.")

    @abstractmethod
    async def collect_domain(self, domain: str, max_bytes: int) -> DomainResponse:
        """Return approved raw evidence and the facts derived from it."""


def canonical_record_name(value: object) -> str:
    if not isinstance(value, str) or len(value) > 254:
        raise ValueError("Invalid DNS name.")
    name = value.removesuffix(".").lower()
    labels = name.split(".")
    if len(labels) < 2 or not all(
        0 < len(label) <= 63 and label.isascii() and label[0].isalnum()
        and label[-1].isalnum() and all(char.isalnum() or char == "-" for char in label)
        for label in labels
    ):
        raise ValueError("Invalid DNS name.")
    return name


def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Duplicate DNS response field.")
    return fields


async def fetch_domain_json(url, max_bytes, transport, media_types, params=None):
    async with asyncio.timeout(8), httpx.AsyncClient(
        transport=transport, trust_env=False, follow_redirects=False,
    ) as client:
        async with client.stream(
            "GET", url, params=params,
            headers={"Accept": ", ".join(sorted(media_types)), "Accept-Encoding": "identity"},
        ) as response:
            response.raise_for_status()
            media_type = response.headers.get("content-type", "").partition(";")[0].strip().lower()
            encoding = response.headers.get("content-encoding", "identity").strip().lower()
            if media_type not in media_types or encoding != "identity":
                raise ValueError("Unrecognized domain records response format.")
            payload = bytearray()
            async for chunk in response.aiter_bytes():
                if len(payload) + len(chunk) > max_bytes:
                    raise ValueError("Response exceeds the evidence limit.")
                payload.extend(chunk)
            return bytes(payload)
