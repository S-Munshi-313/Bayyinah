import asyncio
from datetime import datetime
from typing import Any

import httpx
from pydantic import Field, model_validator

from app.connectors.base import BaseConnector, ConnectorConfig
from app.connectors.records import IntelligenceRecord


NVD_API_URL = "https://services.nvd.nist.gov/rest/json/cves/2.0"


class NVDConfig(ConnectorConfig):
    """Configuration for focused NVD vulnerability searches."""

    cve_id: str | None = Field(
        default=None,
        pattern=r"^CVE-\d{4}-\d{4,}$",
    )

    keyword_search: str | None = Field(
        default=None,
        min_length=2,
        max_length=200,
    )

    results_per_page: int = Field(
        default=20,
        ge=1,
        le=100,
    )

    @model_validator(mode="after")
    def validate_search_input(self):
        if bool(self.cve_id) == bool(self.keyword_search):
            raise ValueError(
                "Provide exactly one of cve_id or keyword_search."
            )
        return self


class NVDConnector(BaseConnector):
    name = "nvd"
    description = "National Vulnerability Database CVE API connector"

    config_schema = NVDConfig

    def __init__(
        self,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self._transport = transport

    async def fetch_advisory_bytes(self, cve_id: str, max_bytes: int) -> bytes:
        """Retrieve one advisory from NVD without following response links."""
        return await self._fetch_json_bytes({"cveIds": cve_id}, max_bytes)

    async def fetch_update_page(
        self, start: datetime, end: datetime, offset: int, page_size: int,
        max_bytes: int,
    ) -> bytes:
        return await self._fetch_json_bytes({
            "lastModStartDate": start.isoformat(timespec="milliseconds"),
            "lastModEndDate": end.isoformat(timespec="milliseconds"),
            "startIndex": offset,
            "resultsPerPage": page_size,
        }, max_bytes)

    async def _fetch_json_bytes(self, params: dict[str, Any], max_bytes: int) -> bytes:
        async with asyncio.timeout(20), httpx.AsyncClient(
            transport=self._transport,
            trust_env=False,
            follow_redirects=False,
        ) as client:
            async with client.stream(
                "GET", NVD_API_URL, params=params,
                headers={"Accept": "application/json", "Accept-Encoding": "identity"},
            ) as response:
                response.raise_for_status()
                media_type = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                encoding = response.headers.get("content-encoding", "identity").strip().lower()
                if media_type != "application/json" or encoding != "identity":
                    raise ValueError("Unexpected advisory response media type or encoding.")

                payload = bytearray()
                async for chunk in response.aiter_bytes():
                    if len(payload) + len(chunk) > max_bytes:
                        raise ValueError("Advisory response exceeds the evidence limit.")
                    payload.extend(chunk)
                return bytes(payload)

    async def collect(
        self,
        config: NVDConfig,
    ) -> list[IntelligenceRecord]:
        if not isinstance(config, NVDConfig):
            raise TypeError("Expected validated NVDConfig.")

        params: dict[str, Any] = {
            "resultsPerPage": config.results_per_page,
        }

        if config.cve_id:
            params["cveId"] = config.cve_id
        else:
            params["keywordSearch"] = config.keyword_search

        async with httpx.AsyncClient(
            timeout=20.0,
            transport=self._transport,
        ) as client:
            response = await client.get(
                NVD_API_URL,
                params=params,
            )
            response.raise_for_status()
            payload = response.json()

        vulnerabilities = payload.get("vulnerabilities")

        if not isinstance(vulnerabilities, list):
            raise ValueError("Unexpected NVD API response format.")

        records = []

        for entry in vulnerabilities:
            cve = entry.get("cve")

            if not isinstance(cve, dict):
                continue

            record = self._parse_cve(cve)

            if record is not None:
                records.append(record)

        return records

    @staticmethod
    def _parse_cve(
        cve: dict[str, Any],
    ) -> IntelligenceRecord | None:
        cve_id = cve.get("id")

        if not isinstance(cve_id, str):
            return None

        descriptions = cve.get("descriptions", [])

        description = next(
            (
                item.get("value")
                for item in descriptions
                if item.get("lang") == "en"
                and isinstance(item.get("value"), str)
            ),
            None,
        )

        if not description:
            description = "No English description provided by NVD."

        published_at = None
        published = cve.get("published")

        if isinstance(published, str):
            try:
                published_at = datetime.fromisoformat(
                    published.replace("Z", "+00:00")
                )
            except ValueError:
                published_at = None

        tags = ["cve", "vulnerability"]

        for weakness in cve.get("weaknesses", []):
            for detail in weakness.get("description", []):
                value = detail.get("value")

                if (
                    detail.get("lang") == "en"
                    and isinstance(value, str)
                    and value.startswith("CWE-")
                ):
                    tags.append(value)

        return IntelligenceRecord(
            external_id=cve_id,
            title=f"{cve_id} — Vulnerability",
            content=description,
            source_url=f"https://nvd.nist.gov/vuln/detail/{cve_id}",
            content_type="vulnerability",
            published_at=published_at,
            verification_status="unverified",
            tags=sorted(set(tags)),
        )
