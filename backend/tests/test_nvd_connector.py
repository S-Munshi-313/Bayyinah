import asyncio
import json

import httpx
import pytest
from pydantic import ValidationError

from app.connectors.base import ConnectorExecutionError
from app.connectors.nvd import NVDConnector, NVDConfig
from app.connectors.records import IntelligenceRecord


SAMPLE_RESPONSE = {
    "resultsPerPage": 1,
    "startIndex": 0,
    "totalResults": 1,
    "vulnerabilities": [
        {
            "cve": {
                "id": "CVE-2026-12345",
                "published": "2026-01-15T10:00:00.000",
                "descriptions": [
                    {
                        "lang": "en",
                        "value": "Example vulnerability description.",
                    }
                ],
                "weaknesses": [
                    {
                        "description": [
                            {
                                "lang": "en",
                                "value": "CWE-79",
                            }
                        ]
                    }
                ],
            }
        }
    ],
}


def mock_transport(response_data, status_code=200):
    def handler(request):
        return httpx.Response(
            status_code=status_code,
            json=response_data,
            request=request,
        )

    return httpx.MockTransport(handler)


def test_nvd_config_accepts_cve_id():
    config = NVDConfig(cve_id="CVE-2026-12345")

    assert config.cve_id == "CVE-2026-12345"
    assert config.results_per_page == 20


def test_nvd_config_requires_exactly_one_search_input():
    with pytest.raises(ValidationError):
        NVDConfig()

    with pytest.raises(ValidationError):
        NVDConfig(
            cve_id="CVE-2026-12345",
            keyword_search="example",
        )


def test_nvd_config_rejects_invalid_cve_id():
    with pytest.raises(ValidationError):
        NVDConfig(cve_id="INVALID-ID")


def test_nvd_connector_normalizes_response():
    connector = NVDConnector(
        transport=mock_transport(SAMPLE_RESPONSE)
    )

    config = NVDConfig(cve_id="CVE-2026-12345")

    records = asyncio.run(connector.collect(config))

    assert len(records) == 1

    record = records[0]

    assert isinstance(record, IntelligenceRecord)
    assert record.external_id == "CVE-2026-12345"
    assert record.content == "Example vulnerability description."
    assert record.content_type == "vulnerability"
    assert "CWE-79" in record.tags
    assert record.source_url == (
        "https://nvd.nist.gov/vuln/detail/CVE-2026-12345"
    )


def test_nvd_connector_handles_http_errors():
    connector = NVDConnector(
        transport=mock_transport(
            {"message": "Service unavailable"},
            status_code=503,
        )
    )

    with pytest.raises(ConnectorExecutionError):
        asyncio.run(
            connector.execute({"cve_id": "CVE-2026-12345"})
        )


def test_nvd_connector_rejects_unexpected_response():
    connector = NVDConnector(
        transport=mock_transport(
            {"unexpected": "response"}
        )
    )

    with pytest.raises(ConnectorExecutionError):
        asyncio.run(
            connector.execute({"cve_id": "CVE-2026-12345"})
        )