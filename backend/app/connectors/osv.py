
from datetime import datetime, timezone
import re
from typing import Any
from urllib.parse import quote

import httpx
from pydantic import Field, field_validator

from app.connectors.base import BaseConnector, ConnectorConfig
from app.connectors.records import IntelligenceRecord


OSV_API_URL = "https://api.osv.dev/v1/vulns"
OSV_SOURCE_URL = "https://osv.dev/vulnerability"


class OSVConfig(ConnectorConfig):
    """Configuration for OSV advisory lookups."""

    advisory_ids: list[str] = Field(min_length=1, max_length=50)

    @field_validator("advisory_ids")
    @classmethod
    def validate_advisory_ids(cls, values: list[str]) -> list[str]:
        normalized = []

        for value in values:
            if not isinstance(value, str):
                raise ValueError("Advisory IDs must be strings.")

            advisory_id = value.strip()

            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", advisory_id):
                raise ValueError(f"Invalid OSV advisory ID: {value}")

            if advisory_id not in normalized:
                normalized.append(advisory_id)

        return normalized


class OSVConnector(BaseConnector):
    name = "osv"
    description = "OSV open-source vulnerability advisory connector"

    config_schema = OSVConfig

    def __init__(
        self,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self._transport = transport

    async def collect(
        self,
        config: OSVConfig,
    ) -> list[IntelligenceRecord]:
        if not isinstance(config, OSVConfig):
            raise TypeError("Expected validated OSVConfig.")

        records = []

        async with httpx.AsyncClient(
            timeout=30.0,
            transport=self._transport,
        ) as client:
            for advisory_id in config.advisory_ids:
                url = f"{OSV_API_URL}/{quote(advisory_id, safe='')}"

                response = await client.get(url)

                # An unknown advisory ID should not prevent other
                # requested IDs from being collected.
                if response.status_code == 404:
                    continue

                response.raise_for_status()
                payload = response.json()

                if not isinstance(payload, dict):
                    raise ValueError(
                        "Unexpected OSV advisory response format."
                    )

                if payload.get("id") != advisory_id:
                    raise ValueError(
                        "OSV response advisory ID does not match the requested ID."
                    )

                record = self._parse_vulnerability(payload)

                if record is not None:
                    records.append(record)

        return records

    @staticmethod
    def _parse_datetime(value: Any) -> datetime | None:
        if not isinstance(value, str) or not value.strip():
            return None

        try:
            parsed = datetime.fromisoformat(
                value.replace("Z", "+00:00")
            )

            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)

            return parsed.astimezone(timezone.utc)

        except ValueError:
            return None

    @classmethod
    def _parse_vulnerability(
        cls,
        payload: dict[str, Any],
    ) -> IntelligenceRecord | None:
        advisory_id = payload.get("id")

        if (
            not isinstance(advisory_id, str)
            or not advisory_id.strip()
        ):
            return None

        summary = payload.get("summary")
        details = payload.get("details")

        content_parts = []

        if isinstance(summary, str) and summary.strip():
            content_parts.append(f"Summary: {summary}")

        if isinstance(details, str) and details.strip():
            content_parts.append(f"Details:\n{details}")

        aliases = payload.get("aliases", [])

        if not isinstance(aliases, list):
            aliases = []

        valid_aliases = [
            alias.strip()
            for alias in aliases
            if isinstance(alias, str) and alias.strip()
        ]

        if valid_aliases:
            content_parts.append(
                f"Aliases: {', '.join(valid_aliases)}"
            )

        affected = payload.get("affected", [])

        if isinstance(affected, list):
            for item in affected:
                if not isinstance(item, dict):
                    continue

                package = item.get("package", {})

                if not isinstance(package, dict):
                    continue

                package_name = package.get("name")
                ecosystem = package.get("ecosystem")

                if isinstance(package_name, str):
                    package_description = package_name

                    if isinstance(ecosystem, str):
                        package_description += f" ({ecosystem})"

                    content_parts.append(
                        f"Affected package: {package_description}"
                    )

                versions = item.get("versions", [])

                if isinstance(versions, list):
                    valid_versions = [
                        version
                        for version in versions
                        if isinstance(version, str)
                    ]

                    if valid_versions:
                        content_parts.append(
                            "Affected versions: "
                            + ", ".join(valid_versions)
                        )

        references = payload.get("references", [])

        if isinstance(references, list):
            for reference in references:
                if not isinstance(reference, dict):
                    continue

                reference_url = reference.get("url")

                if (
                    isinstance(reference_url, str)
                    and reference_url.startswith(("https://", "http://"))
                ):
                    content_parts.append(
                        f"Reference: {reference_url}"
                    )

        modified = payload.get("modified")
        if isinstance(modified, str):
            content_parts.append(f"Last modified: {modified}")

        content = "\n\n".join(content_parts) or (
            "OSV advisory record. No additional description supplied."
        )

        published_at = cls._parse_datetime(
            payload.get("published")
        )

        tags = ["osv", "open-source", "vulnerability"]

        tags.extend(
            alias
            for alias in valid_aliases
            if alias.startswith(("CVE-", "GHSA-"))
        )

        return IntelligenceRecord(
            external_id=advisory_id,
            title=(
                f"{advisory_id} — {summary}"
                if isinstance(summary, str) and summary.strip()
                else f"{advisory_id} — OSV Vulnerability Advisory"
            ),
            content=content,
            source_url=f"{OSV_SOURCE_URL}/{quote(advisory_id, safe='')}",
            content_type="vulnerability",
            published_at=published_at,
            verification_status="unverified",
            tags=sorted(set(tags)),
        )
