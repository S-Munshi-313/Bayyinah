from datetime import date, datetime, time, timezone
from typing import Any

import httpx

from app.connectors.base import BaseConnector, ConnectorConfig
from app.connectors.records import IntelligenceRecord


CISA_KEV_API_URL = (
    "https://www.cisa.gov/sites/default/files/feeds/"
    "known_exploited_vulnerabilities.json"
)

CISA_KEV_CATALOG_URL = (
    "https://www.cisa.gov/known-exploited-vulnerabilities-catalog"
)


class CISAKEVConfig(ConnectorConfig):
    """Configuration for the CISA KEV catalog connector."""


class CISAKEVConnector(BaseConnector):
    name = "cisa_kev"
    description = (
        "CISA Known Exploited Vulnerabilities catalog connector"
    )

    config_schema = CISAKEVConfig

    def __init__(
        self,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self._transport = transport

    async def collect(
        self,
        config: CISAKEVConfig,
    ) -> list[IntelligenceRecord]:
        if not isinstance(config, CISAKEVConfig):
            raise TypeError("Expected validated CISAKEVConfig.")

        async with httpx.AsyncClient(
            timeout=30.0,
            transport=self._transport,
        ) as client:
            response = await client.get(CISA_KEV_API_URL)
            response.raise_for_status()
            payload = response.json()

        if not isinstance(payload, dict):
            raise ValueError("Unexpected CISA KEV response format.")

        vulnerabilities = payload.get("vulnerabilities")

        if not isinstance(vulnerabilities, list):
            raise ValueError("CISA KEV vulnerabilities must be a list.")

        records = []

        for vulnerability in vulnerabilities:
            if not isinstance(vulnerability, dict):
                continue

            record = self._parse_vulnerability(vulnerability)

            if record is not None:
                records.append(record)

        return records

    @staticmethod
    def _parse_vulnerability(
        vulnerability: dict[str, Any],
    ) -> IntelligenceRecord | None:
        cve_id = vulnerability.get("cveID")

        if (
            not isinstance(cve_id, str)
            or not cve_id.startswith("CVE-")
        ):
            return None

        vendor = vulnerability.get("vendorProject")
        product = vulnerability.get("product")
        name = vulnerability.get("vulnerabilityName")
        description = vulnerability.get("shortDescription")
        date_added = vulnerability.get("dateAdded")
        due_date = vulnerability.get("dueDate")
        required_action = vulnerability.get("requiredAction")

        required_fields = [
            vendor,
            product,
            name,
            description,
            date_added,
            due_date,
            required_action,
        ]

        if not all(
            isinstance(value, str) and value.strip()
            for value in required_fields
        ):
            return None

        try:
            added_date = date.fromisoformat(date_added)
        except ValueError:
            return None

        published_at = datetime.combine(
            added_date,
            time.min,
            tzinfo=timezone.utc,
        )

        content_parts = [
            f"Vendor/Project: {vendor}",
            f"Product: {product}",
            f"Description: {description}",
            f"Date added to CISA KEV: {date_added}",
            f"Remediation due date: {due_date}",
            f"Required action: {required_action}",
        ]

        ransomware_use = vulnerability.get(
            "knownRansomwareCampaignUse"
        )

        if isinstance(ransomware_use, str) and ransomware_use:
            content_parts.append(
                f"Known ransomware campaign use: {ransomware_use}"
            )

        forensic_triage = vulnerability.get("forensicTriage")

        if isinstance(forensic_triage, str) and forensic_triage:
            content_parts.append(
                f"Forensic triage: {forensic_triage}"
            )

        notes = vulnerability.get("notes")

        if isinstance(notes, str) and notes.strip():
            content_parts.append(f"Notes: {notes}")

        cwes = vulnerability.get("cwes", [])

        tags = [
            "cisa-kev",
            "known-exploited",
            "vulnerability",
        ]

        if ransomware_use == "Known":
            tags.append("ransomware-associated")

        if isinstance(cwes, list):
            tags.extend(
                cwe
                for cwe in cwes
                if isinstance(cwe, str)
                and cwe.startswith("CWE-")
            )

        return IntelligenceRecord(
            external_id=cve_id,
            title=f"{cve_id} — {name}",
            content="\n".join(content_parts),
            source_url=CISA_KEV_CATALOG_URL,
            content_type="vulnerability",
            published_at=published_at,
            verification_status="unverified",
            tags=sorted(set(tags)),
        )