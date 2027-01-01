
import asyncio

import httpx
import pytest

from app.connectors.base import (
    ConnectorConfigurationError,
    ConnectorExecutionError,
)
from app.connectors.github_advisories import (
    GitHubAdvisoriesConnector,
)


SAMPLE_ADVISORY = {
    "ghsa_id": "GHSA-ABCD-1234-EFGH",
    "cve_id": "CVE-2025-12345",
    "summary": "Example GitHub security advisory",
    "description": "A vulnerability affects an example package.",
    "type": "reviewed",
    "severity": "high",
    "html_url": "https://github.com/advisories/GHSA-ABCD-1234-EFGH",
    "identifiers": [
        {"type": "GHSA", "value": "GHSA-ABCD-1234-EFGH"},
        {"type": "CVE", "value": "CVE-2025-12345"},
    ],
    "published_at": "2025-01-15T10:30:00Z",
    "updated_at": "2025-02-01T12:00:00Z",
    "vulnerabilities": [
        {
            "package": {
                "name": "example-package",
                "ecosystem": "npm",
            },
            "vulnerable_version_range": "<=1.0.2",
            "first_patched_version": "1.0.3",
        }
    ],
    "cvss_severities": {
        "cvss_v3": {
            "score": 7.6,
            "vector_string": "CVSS:3.1/AV:N/AC:H",
        },
        "cvss_v4": {
            "score": 9.3,
            "vector_string": "CVSS:4.0/AV:N/AC:L",
        },
    },
    "cwes": [
        {
            "cwe_id": "CWE-400",
            "name": "Uncontrolled Resource Consumption",
        }
    ],
    "references": [
        "https://nvd.nist.gov/vuln/detail/CVE-2025-12345",
    ],
}


def create_connector(responses):
    """Create a connector with mocked responses keyed by GHSA ID."""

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

    return GitHubAdvisoriesConnector(transport=transport)


def successful_response(advisory):
    return 200, advisory


def test_github_collect_returns_normalized_record():
    connector = create_connector({
        SAMPLE_ADVISORY["ghsa_id"]: successful_response(
            SAMPLE_ADVISORY
        )
    })

    records = asyncio.run(
        connector.execute({
            "advisory_ids": [SAMPLE_ADVISORY["ghsa_id"]]
        })
    )

    assert len(records) == 1

    record = records[0]

    assert record.external_id == "GHSA-ABCD-1234-EFGH"
    assert record.content_type == "vulnerability"
    assert "Example GitHub security advisory" in record.title


def test_github_collect_preserves_cve_identifier():
    connector = create_connector({
        SAMPLE_ADVISORY["ghsa_id"]: successful_response(
            SAMPLE_ADVISORY
        )
    })

    records = asyncio.run(
        connector.execute({
            "advisory_ids": [SAMPLE_ADVISORY["ghsa_id"]]
        })
    )

    assert "CVE-2025-12345" in records[0].content
    assert "CVE-2025-12345" in records[0].tags


def test_github_collect_preserves_package_information():
    connector = create_connector({
        SAMPLE_ADVISORY["ghsa_id"]: successful_response(
            SAMPLE_ADVISORY
        )
    })

    records = asyncio.run(
        connector.execute({
            "advisory_ids": [SAMPLE_ADVISORY["ghsa_id"]]
        })
    )

    content = records[0].content

    assert "example-package" in content
    assert "npm" in content
    assert "<=1.0.2" in content
    assert "1.0.3" in content


def test_github_collect_preserves_cvss_information():
    connector = create_connector({
        SAMPLE_ADVISORY["ghsa_id"]: successful_response(
            SAMPLE_ADVISORY
        )
    })

    records = asyncio.run(
        connector.execute({
            "advisory_ids": [SAMPLE_ADVISORY["ghsa_id"]]
        })
    )

    content = records[0].content

    assert "CVSS_V3 score: 7.6" in content
    assert "CVSS_V4 score: 9.3" in content
    assert "CVSS:3.1/AV:N/AC:H" in content


def test_github_collect_preserves_cwe_information():
    connector = create_connector({
        SAMPLE_ADVISORY["ghsa_id"]: successful_response(
            SAMPLE_ADVISORY
        )
    })

    records = asyncio.run(
        connector.execute({
            "advisory_ids": [SAMPLE_ADVISORY["ghsa_id"]]
        })
    )

    assert "CWE-400" in records[0].content
    assert "CWE-400" in records[0].tags


def test_github_collect_preserves_references():
    connector = create_connector({
        SAMPLE_ADVISORY["ghsa_id"]: successful_response(
            SAMPLE_ADVISORY
        )
    })

    records = asyncio.run(
        connector.execute({
            "advisory_ids": [SAMPLE_ADVISORY["ghsa_id"]]
        })
    )

    assert (
        "https://nvd.nist.gov/vuln/detail/CVE-2025-12345"
        in records[0].content
    )


def test_github_collect_adds_severity_tag():
    connector = create_connector({
        SAMPLE_ADVISORY["ghsa_id"]: successful_response(
            SAMPLE_ADVISORY
        )
    })

    records = asyncio.run(
        connector.execute({
            "advisory_ids": [SAMPLE_ADVISORY["ghsa_id"]]
        })
    )

    assert "severity:high" in records[0].tags


def test_github_collect_handles_multiple_advisories():
    second_advisory = {
        **SAMPLE_ADVISORY,
        "ghsa_id": "GHSA-WXYZ-1234-ABCD",
        "summary": "Another example advisory",
    }

    connector = create_connector({
        SAMPLE_ADVISORY["ghsa_id"]: successful_response(
            SAMPLE_ADVISORY
        ),
        second_advisory["ghsa_id"]: successful_response(
            second_advisory
        ),
    })

    records = asyncio.run(
        connector.execute({
            "advisory_ids": [
                SAMPLE_ADVISORY["ghsa_id"],
                second_advisory["ghsa_id"],
            ]
        })
    )

    assert len(records) == 2
    assert records[0].external_id == SAMPLE_ADVISORY["ghsa_id"]
    assert records[1].external_id == second_advisory["ghsa_id"]


def test_github_collect_continues_after_not_found():
    connector = create_connector({
        SAMPLE_ADVISORY["ghsa_id"]: successful_response(
            SAMPLE_ADVISORY
        ),
    })

    records = asyncio.run(
        connector.execute({
            "advisory_ids": [
                "GHSA-0000-0000-0000",
                SAMPLE_ADVISORY["ghsa_id"],
            ]
        })
    )

    assert len(records) == 1
    assert records[0].external_id == SAMPLE_ADVISORY["ghsa_id"]


def test_github_collect_returns_empty_when_all_ids_not_found():
    connector = create_connector({})

    records = asyncio.run(
        connector.execute({
            "advisory_ids": ["GHSA-0000-0000-0000"]
        })
    )

    assert records == []


def test_github_collect_rejects_invalid_response_format():
    connector = GitHubAdvisoriesConnector(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                json=["unexpected", "list"],
            )
        )
    )

    with pytest.raises(ConnectorExecutionError):
        asyncio.run(
            connector.execute({
                "advisory_ids": ["GHSA-ABCD-1234-EFGH"]
            })
        )


def test_github_collect_rejects_mismatched_response_id():
    wrong_advisory = {
        **SAMPLE_ADVISORY,
        "ghsa_id": "GHSA-WXYZ-1234-ABCD",
    }

    connector = create_connector({
        SAMPLE_ADVISORY["ghsa_id"]: successful_response(
            wrong_advisory
        )
    })

    with pytest.raises(ConnectorExecutionError):
        asyncio.run(
            connector.execute({
                "advisory_ids": [SAMPLE_ADVISORY["ghsa_id"]]
            })
        )


def test_github_collect_handles_http_errors():
    connector = create_connector({
        SAMPLE_ADVISORY["ghsa_id"]: (
            500,
            {"message": "Server error"},
        )
    })

    with pytest.raises(ConnectorExecutionError):
        asyncio.run(
            connector.execute({
                "advisory_ids": [SAMPLE_ADVISORY["ghsa_id"]]
            })
        )


def test_github_record_has_source_attribution():
    connector = create_connector({
        SAMPLE_ADVISORY["ghsa_id"]: successful_response(
            SAMPLE_ADVISORY
        )
    })

    records = asyncio.run(
        connector.execute({
            "advisory_ids": [SAMPLE_ADVISORY["ghsa_id"]]
        })
    )

    assert records[0].source_url == (
        "https://github.com/advisories/GHSA-ABCD-1234-EFGH"
    )


def test_github_record_parses_published_date():
    connector = create_connector({
        SAMPLE_ADVISORY["ghsa_id"]: successful_response(
            SAMPLE_ADVISORY
        )
    })

    records = asyncio.run(
        connector.execute({
            "advisory_ids": [SAMPLE_ADVISORY["ghsa_id"]]
        })
    )

    assert records[0].published_at.isoformat() == (
        "2025-01-15T10:30:00+00:00"
    )


def test_github_config_rejects_empty_advisory_list():
    connector = GitHubAdvisoriesConnector()

    with pytest.raises(ConnectorConfigurationError):
        connector.validate_config({"advisory_ids": []})


def test_github_config_rejects_invalid_advisory_id():
    connector = GitHubAdvisoriesConnector()

    with pytest.raises(ConnectorConfigurationError):
        connector.validate_config({
            "advisory_ids": ["not-a-valid-ghsa"]
        })


def test_github_config_normalizes_and_deduplicates_ids():
    connector = GitHubAdvisoriesConnector()

    config = connector.validate_config({
        "advisory_ids": [
            " GHSA-ABCD-1234-EFGH ",
            "GHSA-ABCD-1234-EFGH",
        ]
    })

    assert config.advisory_ids == [
        "GHSA-ABCD-1234-EFGH"
    ]


def test_github_collect_handles_missing_optional_fields():
    minimal_advisory = {
        "ghsa_id": "GHSA-ABCD-1234-EFGH",
    }

    connector = create_connector({
        minimal_advisory["ghsa_id"]: successful_response(
            minimal_advisory
        )
    })

    records = asyncio.run(
        connector.execute({
            "advisory_ids": [minimal_advisory["ghsa_id"]]
        })
    )

    assert len(records) == 1
    assert records[0].external_id == "GHSA-ABCD-1234-EFGH"
    assert records[0].content_type == "vulnerability"
