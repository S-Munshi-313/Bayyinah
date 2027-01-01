
import asyncio

import httpx
import pytest

from app.connectors.base import (
    ConnectorConfigurationError,
    ConnectorExecutionError,
)
from app.connectors.osv import (
    OSV_API_URL,
    OSVConnector,
)


SAMPLE_ADVISORY = {
    "id": "GHSA-abcd-1234-efgh",
    "summary": "Example vulnerability in a package",
    "details": "A vulnerability affects an example package.",
    "published": "2025-01-15T10:30:00Z",
    "modified": "2025-02-01T12:00:00Z",
    "aliases": [
        "CVE-2025-12345",
        "GHSA-abcd-1234-efgh",
    ],
    "affected": [
        {
            "package": {
                "name": "example-package",
                "ecosystem": "PyPI",
            },
            "versions": ["1.0.0", "1.1.0"],
        }
    ],
    "references": [
        {
            "type": "WEB",
            "url": "https://example.com/security-advisory",
        }
    ],
}


def create_connector(responses):
    """Create a connector with mocked responses keyed by advisory ID."""

    def handler(request):
        advisory_id = request.url.path.rsplit("/", 1)[-1]

        if advisory_id not in responses:
            return httpx.Response(404)

        status_code, payload = responses[advisory_id]

        return httpx.Response(
            status_code,
            json=payload,
        )

    transport = httpx.MockTransport(handler)

    return OSVConnector(transport=transport)


def successful_response(advisory):
    return 200, advisory


def test_osv_collect_returns_normalized_record():
    connector = create_connector({
        SAMPLE_ADVISORY["id"]: successful_response(
            SAMPLE_ADVISORY
        )
    })

    records = asyncio.run(
        connector.execute({
            "advisory_ids": [SAMPLE_ADVISORY["id"]]
        })
    )

    assert len(records) == 1

    record = records[0]

    assert record.external_id == "GHSA-abcd-1234-efgh"
    assert record.content_type == "vulnerability"
    assert "Example vulnerability" in record.title


def test_osv_collect_preserves_aliases():
    connector = create_connector({
        SAMPLE_ADVISORY["id"]: successful_response(
            SAMPLE_ADVISORY
        )
    })

    records = asyncio.run(
        connector.execute({
            "advisory_ids": [SAMPLE_ADVISORY["id"]]
        })
    )

    record = records[0]

    assert "CVE-2025-12345" in record.content
    assert "GHSA-abcd-1234-efgh" in record.content
    assert "CVE-2025-12345" in record.tags


def test_osv_collect_preserves_affected_packages():
    connector = create_connector({
        SAMPLE_ADVISORY["id"]: successful_response(
            SAMPLE_ADVISORY
        )
    })

    records = asyncio.run(
        connector.execute({
            "advisory_ids": [SAMPLE_ADVISORY["id"]]
        })
    )

    content = records[0].content

    assert "example-package" in content
    assert "PyPI" in content
    assert "1.0.0" in content
    assert "1.1.0" in content


def test_osv_collect_preserves_references():
    connector = create_connector({
        SAMPLE_ADVISORY["id"]: successful_response(
            SAMPLE_ADVISORY
        )
    })

    records = asyncio.run(
        connector.execute({
            "advisory_ids": [SAMPLE_ADVISORY["id"]]
        })
    )

    assert (
        "https://example.com/security-advisory"
        in records[0].content
    )


def test_osv_collect_handles_multiple_advisories():
    second_advisory = {
        **SAMPLE_ADVISORY,
        "id": "OSV-2025-123",
        "summary": "Another example vulnerability",
    }

    connector = create_connector({
        SAMPLE_ADVISORY["id"]: successful_response(
            SAMPLE_ADVISORY
        ),
        second_advisory["id"]: successful_response(
            second_advisory
        ),
    })

    records = asyncio.run(
        connector.execute({
            "advisory_ids": [
                SAMPLE_ADVISORY["id"],
                second_advisory["id"],
            ]
        })
    )

    assert len(records) == 2
    assert records[0].external_id == SAMPLE_ADVISORY["id"]
    assert records[1].external_id == second_advisory["id"]


def test_osv_collect_continues_after_not_found():
    second_advisory = {
        **SAMPLE_ADVISORY,
        "id": "OSV-2025-123",
    }

    connector = create_connector({
        second_advisory["id"]: successful_response(
            second_advisory
        ),
    })

    records = asyncio.run(
        connector.execute({
            "advisory_ids": [
                "GHSA-not-found-0000-0000",
                second_advisory["id"],
            ]
        })
    )

    assert len(records) == 1
    assert records[0].external_id == "OSV-2025-123"


def test_osv_collect_returns_empty_list_when_all_ids_not_found():
    connector = create_connector({})

    records = asyncio.run(
        connector.execute({
            "advisory_ids": ["GHSA-not-found-0000-0000"]
        })
    )

    assert records == []


def test_osv_collect_rejects_invalid_response_format():
    connector = create_connector({
        SAMPLE_ADVISORY["id"]: (200, {"unexpected": "data"})
    })

    with pytest.raises(ConnectorExecutionError):
        asyncio.run(
            connector.execute({
                "advisory_ids": [SAMPLE_ADVISORY["id"]]
            })
        )


def test_osv_collect_rejects_mismatched_response_id():
    wrong_advisory = {
        **SAMPLE_ADVISORY,
        "id": "OSV-2025-999",
    }

    connector = create_connector({
        SAMPLE_ADVISORY["id"]: successful_response(
            wrong_advisory
        )
    })

    with pytest.raises(ConnectorExecutionError):
        asyncio.run(
            connector.execute({
                "advisory_ids": [SAMPLE_ADVISORY["id"]]
            })
        )


def test_osv_collect_handles_http_errors():
    connector = create_connector({
        SAMPLE_ADVISORY["id"]: (500, {"message": "Server error"})
    })

    with pytest.raises(ConnectorExecutionError):
        asyncio.run(
            connector.execute({
                "advisory_ids": [SAMPLE_ADVISORY["id"]]
            })
        )


def test_osv_record_has_source_attribution():
    connector = create_connector({
        SAMPLE_ADVISORY["id"]: successful_response(
            SAMPLE_ADVISORY
        )
    })

    records = asyncio.run(
        connector.execute({
            "advisory_ids": [SAMPLE_ADVISORY["id"]]
        })
    )

    assert records[0].source_url == (
        "https://osv.dev/vulnerability/"
        "GHSA-abcd-1234-efgh"
    )


def test_osv_record_parses_published_date():
    connector = create_connector({
        SAMPLE_ADVISORY["id"]: successful_response(
            SAMPLE_ADVISORY
        )
    })

    records = asyncio.run(
        connector.execute({
            "advisory_ids": [SAMPLE_ADVISORY["id"]]
        })
    )

    assert records[0].published_at.isoformat() == (
        "2025-01-15T10:30:00+00:00"
    )


def test_osv_config_rejects_empty_advisory_list():
    connector = OSVConnector()

    with pytest.raises(ConnectorConfigurationError):
        connector.validate_config({"advisory_ids": []})


def test_osv_config_rejects_invalid_advisory_id():
    connector = OSVConnector()

    with pytest.raises(ConnectorConfigurationError):
        connector.validate_config({
            "advisory_ids": ["invalid advisory ID"]
        })


def test_osv_config_normalizes_and_deduplicates_ids():
    connector = OSVConnector()

    config = connector.validate_config({
        "advisory_ids": [
            " GHSA-abcd-1234-efgh ",
            "GHSA-abcd-1234-efgh",
        ]
    })

    assert config.advisory_ids == [
        "GHSA-abcd-1234-efgh"
    ]


def test_osv_collect_handles_advisory_without_optional_fields():
    minimal_advisory = {
        "id": "OSV-2025-456",
    }

    connector = create_connector({
        minimal_advisory["id"]: successful_response(
            minimal_advisory
        )
    })

    records = asyncio.run(
        connector.execute({
            "advisory_ids": [minimal_advisory["id"]]
        })
    )

    assert len(records) == 1
    assert records[0].external_id == "OSV-2025-456"
    assert records[0].content_type == "vulnerability"
