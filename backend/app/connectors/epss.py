
import re
from datetime import date, datetime, time, timezone
from typing import Any

import httpx
from pydantic import Field, field_validator

from app.connectors.base import BaseConnector, ConnectorConfig
from app.connectors.records import IntelligenceRecord


EPSS_API_URL = "https://api.first.org/data/v1/epss"

EPSS_SOURCE_URL = "https://www.first.org/epss/"


class EPSSConfig(ConnectorConfig):
    """Configuration for looking up EPSS scores by CVE ID."""

    cve_ids: list[str] = Field(min_length=1, max_length=100)

    @field_validator("cve_ids")
    @classmethod
    def validate_cve_ids(cls, values: list[str]) -> list[str]:
        normalized = []

        for value in values:
            if not isinstance(value, str):
                raise ValueError("Every CVE ID must be a string.")

            cve_id = value.strip().upper()

            if not re.fullmatch(r"CVE-\d{4}-\d{4,}", cve_id):
                raise ValueError(f"Invalid CVE ID: {value}")

            if cve_id not in normalized:
                normalized.append(cve_id)

        return normalized


class EPSSConnector(BaseConnector):
    name = "epss"
    description = (
        "FIRST Exploit Prediction Scoring System vulnerability "
        "probability and percentile lookup"
    )

    config_schema = EPSSConfig

    def __init__(
        self,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self._transport = transport

    async def collect(
        self,
        config: EPSSConfig,
    ) -> list[IntelligenceRecord]:
        if not isinstance(config, EPSSConfig):
            raise TypeError("Expected validated EPSSConfig.")

        params = {
            "cve": ",".join(config.cve_ids),
        }

        async with httpx.AsyncClient(
            timeout=30.0,
            transport=self._transport,
        ) as client:
            response = await client.get(
                EPSS_API_URL,
                params=params,
            )
            response.raise_for_status()
            payload = response.json()

        if not isinstance(payload, dict):
            raise ValueError("Unexpected EPSS response format.")

        data = payload.get("data")

        if not isinstance(data, list):
            raise ValueError("EPSS response data must be a list.")

        records = []

        for item in data:
            if not isinstance(item, dict):
                continue

            record = self._parse_score(item)

            if record is not None:
                records.append(record)

        return records

    @staticmethod
    def _parse_score(
        item: dict[str, Any],
    ) -> IntelligenceRecord | None:
        cve_id = item.get("cve")
        epss_value = item.get("epss")
        percentile_value = item.get("percentile")
        score_date = item.get("date")

        if (
            not isinstance(cve_id, str)
            or not re.fullmatch(r"CVE-\d{4}-\d{4,}", cve_id)
        ):
            return None

        try:
            epss_score = float(epss_value)
            percentile = float(percentile_value)
        except (TypeError, ValueError):
            return None

        if not (
            0.0 <= epss_score <= 1.0
            and 0.0 <= percentile <= 1.0
        ):
            return None

        if not isinstance(score_date, str):
            return None

        try:
            parsed_date = date.fromisoformat(score_date)
        except ValueError:
            return None

        published_at = datetime.combine(
            parsed_date,
            time.min,
            tzinfo=timezone.utc,
        )

        content = (
            f"EPSS probability: {epss_score:.9f} "
            f"({epss_score * 100:.4f}%)\n"
            f"EPSS percentile: {percentile:.9f} "
            f"({percentile * 100:.4f}%)\n"
            f"Score date: {score_date}\n"
            "Interpretation: EPSS estimates the probability of "
            "observed exploitation activity for this vulnerability "
            "over the next 30 days. The percentile represents its "
            "relative ranking among scored vulnerabilities."
        )

        return IntelligenceRecord(
            external_id=cve_id,
            title=f"{cve_id} — FIRST EPSS Exploitation Probability",
            content=content,
            source_url=EPSS_SOURCE_URL,
            content_type="vulnerability",
            published_at=published_at,
            verification_status="unverified",
            tags=[
                "epss",
                "first",
                "vulnerability",
                "exploit-prediction",
            ],
        )
