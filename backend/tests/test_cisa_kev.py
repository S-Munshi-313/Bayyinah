import asyncio
from datetime import datetime, timezone

import httpx
import pytest

from app.connectors.base import ConnectorExecutionError
from app.connectors.cisa_kev import (
    CISA_KEV_API_URL,
    CISAKEVConnector,
)


SAMPLE_VULNERABILITY = {
    "cveID": "CVE-2021-44228",
    "vendorProject": "Apache",
    "product": "Log4j2",
    "vulnerabilityName": "Apache Log4j2 Remote Code Execution Vulnerability",
    "dateAdded": "2021-12-10",
    "shortDescription": "Apache Log4j2 contains a vulnerability.",
    "requiredAction": "Apply updates according to vendor instructions.",
    "dueDate": "2021-12-24",
    "knownRansomwareCampaignUse": "Known",
    "notes": "Sample CISA KEV record.",
    "cwes": ["CWE-502", "CWE-400"],
}


def create_connector(payload, status_code=200):
    def handler(request):
        assert str(request.url).startswith(CISA_KEV_API_URL)
        return httpx.Response(
            status_code,
            json=payload,
        )

    transport = httpx.MockTransport(handler)
    return CISAKEVConnector(transport=transport)


def test_cisa_kev_collect_returns_normalized_record():
    payload = {
        "vulnerabilities": [SAMPLE_VULNERABILITY]
    }

    connector = create_connector(payload)

    records = asyncio.run(connector.execute())

    assert len(records) == 1

    record = records[0]

    assert record.external_id == "CVE-2021-44228"
    assert record.content_type == "vulnerability"
    assert "Apache" in record.content
    assert "Log4j2" in record.content
    assert "2021-12-10" in record.content
    assert "2021-12-24" in record.content


def test_cisa_kev_collect_extracts_cwe_tags():
    payload = {
        "vulnerabilities": [SAMPLE_VULNERABILITY]
    }

    connector = create_connector(payload)

    records = asyncio.run(connector.execute())

    assert "CWE-502" in records[0].tags
    assert "CWE-400" in records[0].tags


def test_cisa_kev_collect_extracts_ransomware_tag():
    payload = {
        "vulnerabilities": [SAMPLE_VULNERABILITY]
    }

    connector = create_connector(payload)

    records = asyncio.run(connector.execute())

    assert "ransomware-associated" in records[0].tags


def test_cisa_kev_collect_handles_multiple_records():
    second_vulnerability = {
        **SAMPLE_VULNERABILITY,
        "cveID": "CVE-2022-0001",
        "knownRansomwareCampaignUse": "Unknown",
    }

    payload = {
        "vulnerabilities": [
            SAMPLE_VULNERABILITY,
            second_vulnerability,
        ]
    }

    connector = create_connector(payload)

    records = asyncio.run(connector.execute())

    assert len(records) == 2
    assert records[0].external_id == "CVE-2021-44228"
    assert records[1].external_id == "CVE-2022-0001"


def test_cisa_kev_collect_skips_invalid_records():
    invalid_record = {
        "cveID": "INVALID-ID",
        "vendorProject": "Example",
    }

    payload = {
        "vulnerabilities": [
            SAMPLE_VULNERABILITY,
            invalid_record,
            "invalid-entry",
        ]
    }

    connector = create_connector(payload)

    records = asyncio.run(connector.execute())

    assert len(records) == 1
    assert records[0].external_id == "CVE-2021-44228"


def test_cisa_kev_collect_returns_empty_list_for_empty_catalog():
    connector = create_connector({"vulnerabilities": []})

    records = asyncio.run(connector.execute())

    assert records == []


def test_cisa_kev_collect_rejects_invalid_response_format():
    connector = create_connector({"unexpected": []})

    with pytest.raises(ConnectorExecutionError):
        asyncio.run(connector.execute())


def test_cisa_kev_collect_handles_http_errors():
    connector = create_connector(
        {"message": "Server error"},
        status_code=500,
    )

    with pytest.raises(ConnectorExecutionError):
        asyncio.run(connector.execute())


def test_cisa_kev_record_uses_catalog_added_date():
    payload = {
        "vulnerabilities": [SAMPLE_VULNERABILITY]
    }

    connector = create_connector(payload)

    records = asyncio.run(connector.execute())

    assert records[0].published_at == datetime(
        2021,
        12,
        10,
        tzinfo=timezone.utc,
    )


def test_cisa_kev_record_has_source_attribution():
    payload = {
        "vulnerabilities": [SAMPLE_VULNERABILITY]
    }

    connector = create_connector(payload)

    records = asyncio.run(connector.execute())

    assert records[0].source_url == (
        "https://www.cisa.gov/known-exploited-vulnerabilities-catalog"
    )


def test_cisa_kev_config_rejects_unexpected_fields():
    connector = CISAKEVConnector()

    with pytest.raises(Exception):
        connector.validate_config({"unknown_option": True})