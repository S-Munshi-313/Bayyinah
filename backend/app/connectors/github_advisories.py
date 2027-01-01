
from datetime import datetime, timezone
import re
from typing import Any
from urllib.parse import quote

import httpx
from pydantic import Field, field_validator

from app.connectors.base import BaseConnector, ConnectorConfig
from app.connectors.records import IntelligenceRecord


GITHUB_ADVISORIES_API_URL = "https://api.github.com/advisories"
GITHUB_ADVISORIES_SOURCE_URL = "https://github.com/advisories"


class GitHubAdvisoriesConfig(ConnectorConfig):
    """Configuration for GitHub Security Advisory lookups."""

    advisory_ids: list[str] = Field(min_length=1, max_length=50)

    @field_validator("advisory_ids")
    @classmethod
    def validate_advisory_ids(cls, values: list[str]) -> list[str]:
        normalized = []

        for value in values:
            if not isinstance(value, str):
                raise ValueError("Advisory IDs must be strings.")

            advisory_id = value.strip().upper()

            if not re.fullmatch(
                r"GHSA-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}",
                advisory_id,
            ):
                raise ValueError(
                    f"Invalid GitHub Security Advisory ID: {value}"
                )

            if advisory_id not in normalized:
                normalized.append(advisory_id)

        return normalized


class GitHubAdvisoriesConnector(BaseConnector):
    name = "github_advisories"
    description = "GitHub public security advisory connector"
    config_schema = GitHubAdvisoriesConfig

    def __init__(self, transport: httpx.AsyncBaseTransport | None = None):
        self._transport = transport

    async def collect(
        self,
        config: GitHubAdvisoriesConfig,
    ) -> list[IntelligenceRecord]:
        if not isinstance(config, GitHubAdvisoriesConfig):
            raise TypeError("Expected validated GitHubAdvisoriesConfig.")

        records = []

        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2026-03-10",
            "User-Agent": "Bayyinah-OSINT-Platform",
        }

        async with httpx.AsyncClient(
            timeout=30.0,
            transport=self._transport,
            headers=headers,
        ) as client:
            for advisory_id in config.advisory_ids:
                url = (
                    f"{GITHUB_ADVISORIES_API_URL}/"
                    f"{quote(advisory_id, safe='')}"
                )

                response = await client.get(url)

                # An unknown advisory should not prevent other lookups.
                if response.status_code == 404:
                    continue

                response.raise_for_status()
                payload = response.json()

                returned_advisory_id = payload.get("ghsa_id")

                if (
                    not isinstance(returned_advisory_id, str)
                    or returned_advisory_id.upper() != advisory_id.upper()
                ):
                    raise ValueError(
                        "GitHub response advisory ID does not match "
                        "the requested ID."
                    )


                record = self._parse_advisory(payload)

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
    def _parse_advisory(
        cls,
        payload: dict[str, Any],
    ) -> IntelligenceRecord | None:
        advisory_id = payload.get("ghsa_id")

        if not isinstance(advisory_id, str) or not advisory_id.strip():
            return None

        summary = payload.get("summary")
        description = payload.get("description")
        content_parts = []

        if isinstance(description, str) and description.strip():
            content_parts.append(f"Description:\n{description}")

        identifiers = payload.get("identifiers", [])

        if isinstance(identifiers, list):
            for identifier in identifiers:
                if not isinstance(identifier, dict):
                    continue

                identifier_type = identifier.get("type")
                identifier_value = identifier.get("value")

                if (
                    isinstance(identifier_type, str)
                    and isinstance(identifier_value, str)
                ):
                    content_parts.append(
                        f"Identifier ({identifier_type}): "
                        f"{identifier_value}"
                    )

        severity = payload.get("severity")

        if isinstance(severity, str) and severity.strip():
            content_parts.append(f"Severity: {severity}")

        advisory_type = payload.get("type")

        if isinstance(advisory_type, str) and advisory_type.strip():
            content_parts.append(f"Advisory type: {advisory_type}")

        vulnerabilities = payload.get("vulnerabilities", [])

        if isinstance(vulnerabilities, list):
            for vulnerability in vulnerabilities:
                if not isinstance(vulnerability, dict):
                    continue

                package = vulnerability.get("package", {})

                if isinstance(package, dict):
                    package_name = package.get("name")
                    ecosystem = package.get("ecosystem")

                    if isinstance(package_name, str):
                        package_description = package_name

                        if isinstance(ecosystem, str):
                            package_description += f" ({ecosystem})"

                        content_parts.append(
                            f"Affected package: {package_description}"
                        )

                vulnerable_range = vulnerability.get(
                    "vulnerable_version_range"
                )

                if isinstance(vulnerable_range, str):
                    content_parts.append(
                        f"Vulnerable version range: {vulnerable_range}"
                    )

                patched_version = vulnerability.get(
                    "first_patched_version"
                )

                if isinstance(patched_version, str):
                    content_parts.append(
                        f"First patched version: {patched_version}"
                    )

        cvss_severities = payload.get("cvss_severities", {})

        if isinstance(cvss_severities, dict):
            for version, cvss in cvss_severities.items():
                if not isinstance(cvss, dict):
                    continue

                score = cvss.get("score")
                vector = cvss.get("vector_string")

                if score is not None:
                    content_parts.append(
                        f"{version.upper()} score: {score}"
                    )

                if isinstance(vector, str):
                    content_parts.append(
                        f"{version.upper()} vector: {vector}"
                    )

        cwes = payload.get("cwes", [])

        if isinstance(cwes, list):
            for cwe in cwes:
                if not isinstance(cwe, dict):
                    continue

                cwe_id = cwe.get("cwe_id")
                cwe_name = cwe.get("name")

                if isinstance(cwe_id, str):
                    description = cwe_id

                    if isinstance(cwe_name, str):
                        description += f" — {cwe_name}"

                    content_parts.append(f"Weakness: {description}")

        references = payload.get("references", [])

        if isinstance(references, list):
            for reference in references:
                if isinstance(reference, str) and reference.startswith(
                    ("https://", "http://")
                ):
                    content_parts.append(f"Reference: {reference}")

        content = "\n\n".join(content_parts) or (
            "GitHub security advisory. "
            "No additional description supplied."
        )

        tags = [
            "github",
            "security-advisory",
        ]

        if isinstance(severity, str) and severity.strip():
            tags.append(f"severity:{severity.lower()}")

        if isinstance(identifiers, list):
            for identifier in identifiers:
                if not isinstance(identifier, dict):
                    continue

                value = identifier.get("value")

                if isinstance(value, str) and value.strip():
                    tags.append(value.strip())

        if isinstance(cwes, list):
            for cwe in cwes:
                if isinstance(cwe, dict):
                    cwe_id = cwe.get("cwe_id")

                    if isinstance(cwe_id, str):
                        tags.append(cwe_id)

        html_url = payload.get("html_url")

        source_url = (
            html_url
            if isinstance(html_url, str)
            and html_url.startswith("https://")
            else f"{GITHUB_ADVISORIES_SOURCE_URL}/{quote(advisory_id, safe='')}"
        )

        published_at = cls._parse_datetime(
            payload.get("published_at")
        )

        return IntelligenceRecord(
            external_id=advisory_id,
            title=(
                f"{advisory_id} — {summary}"
                if isinstance(summary, str) and summary.strip()
                else f"{advisory_id} — GitHub Security Advisory"
            ),
            content=content,
            source_url=source_url,
            content_type="vulnerability",
            published_at=published_at,
            verification_status="unverified",
            tags=sorted(set(tags)),
        )
