
import asyncio
from datetime import datetime, timezone

import httpx
import pytest

from app.connectors.base import (
    ConnectorConfigurationError,
    ConnectorExecutionError,
)
from app.connectors.epss import (
    EPSS_API_URL,
    EPSSConnector,
)


SAMPLE_SCORE = {
    "cve": "CVE-2021-44228",
    "epss": "0.975",
    "percentile": "0.999",
    "date": "2026-12-01",
}


def create_connector(payload, status_code=200):
    def handler(request):
        assert str(request.url).startswith(EPSS_API_URL)
        return httpx.Response(status_code, json=payload)

    transport = httpx.MockTransport(handler)
    return EPSSConnector(transport=transport)


def test_epss_collect_returns_normalized_record():
    connector = create_connector({"data": [SAMPLE_SCORE]})

    records = asyncio.run(
        connector.execute({"cve_ids": ["CVE-2021-44228"]})
    )

    assert len(records) == 1
    record = records[0]

    assert record.external_id == "CVE-2021-44228"
    assert record.content_type == "vulnerability"
    assert "0.975" in record.content
    assert "0.999" in record.content
    assert "2026-12-01" in record.content


def test_epss_collect_sends_requested_cve_ids():
    requested_ids = ["CVE-2021-44228", "CVE-2022-0001"]

    def handler(request):
        assert request.url.params["cve"] == ",".join(requested_ids)
        return httpx.Response(200, json={"data": []})

    connector = EPSSConnector(
        transport=httpx.MockTransport(handler)
    )

    records = asyncio.run(
        connector.execute({"cve_ids": requested_ids})
    )

    assert records == []


def test_epss_collect_handles_multiple_records():
    second_score = {
        **SAMPLE_SCORE,
        "cve": "CVE-2022-0001",
        "epss": "0.25",
        "percentile": "0.75",
    }

    connector = create_connector(
        {"data": [SAMPLE_SCORE, second_score]}
    )

    records = asyncio.run(
        connector.execute(
            {"cve_ids": ["CVE-2021-44228", "CVE-2022-0001"]}
        )
    )

    assert len(records) == 2
    assert records[0].external_id == "CVE-2021-44228"
    assert records[1].external_id == "CVE-2022-0001"


def test_epss_collect_skips_invalid_records():
    invalid_score = {
        **SAMPLE_SCORE,
        "cve": "INVALID-ID",
    }

    connector = create_connector(
        {"data": [SAMPLE_SCORE, invalid_score, "invalid-entry"]}
    )

    records = asyncio.run(
        connector.execute({"cve_ids": ["CVE-2021-44228"]})
    )

    assert len(records) == 1
    assert records[0].external_id == "CVE-2021-44228"


@pytest.mark.parametrize(
    "epss, percentile",
    [
        ("1.5", "0.5"),
        ("0.5", "-0.1"),
        ("invalid", "0.5"),
        ("0.5", "invalid"),
    ],
)
def test_epss_collect_skips_out_of_range_or_invalid_scores(
    epss,
    percentile,
):
    invalid_score = {
        **SAMPLE_SCORE,
        "epss": epss,
        "percentile": percentile,
    }

    connector = create_connector({"data": [invalid_score]})

    records = asyncio.run(
        connector.execute({"cve_ids": ["CVE-2021-44228"]})
    )

    assert records == []


def test_epss_collect_returns_empty_list_for_empty_response():
    connector = create_connector({"data": []})

    records = asyncio.run(
        connector.execute({"cve_ids": ["CVE-2021-44228"]})
    )

    assert records == []


def test_epss_collect_rejects_invalid_response_format():
    connector = create_connector({"unexpected": []})

    with pytest.raises(ConnectorExecutionError):
        asyncio.run(
            connector.execute({"cve_ids": ["CVE-2021-44228"]})
        )


def test_epss_collect_handles_http_errors():
    connector = create_connector(
        {"message": "Server error"},
        status_code=500,
    )

    with pytest.raises(ConnectorExecutionError):
        asyncio.run(
            connector.execute({"cve_ids": ["CVE-2021-44228"]})
        )


def test_epss_record_uses_score_date():
    connector = create_connector({"data": [SAMPLE_SCORE]})

    records = asyncio.run(
        connector.execute({"cve_ids": ["CVE-2021-44228"]})
    )

    assert records[0].published_at == datetime(
        2026, 12, 1, tzinfo=timezone.utc
    )


def test_epss_record_has_source_attribution():
    connector = create_connector({"data": [SAMPLE_SCORE]})

    records = asyncio.run(
        connector.execute({"cve_ids": ["CVE-2021-44228"]})
    )

    assert records[0].source_url == "https://www.first.org/epss/"


def test_epss_config_rejects_invalid_cve_id():
    connector = EPSSConnector()

    with pytest.raises(ConnectorConfigurationError):
        connector.validate_config({"cve_ids": ["INVALID-ID"]})


def test_epss_config_rejects_empty_cve_list():
    connector = EPSSConnector()

    with pytest.raises(ConnectorConfigurationError):
        connector.validate_config({"cve_ids": []})


def test_epss_config_normalizes_and_deduplicates_cve_ids():
    connector = EPSSConnector()

    config = connector.validate_config(
        {
            "cve_ids": [
                " cve-2021-44228 ",
                "CVE-2021-44228",
            ]
        }
    )

    assert config.cve_ids == ["CVE-2021-44228"]
