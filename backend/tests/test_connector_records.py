from datetime import timezone

import pytest
from pydantic import ValidationError

from app.connectors.records import IntelligenceRecord


def test_create_valid_intelligence_record():
    record = IntelligenceRecord(
        external_id="CVE-2026-12345",
        title="Example vulnerability",
        content="Example vulnerability description.",
        source_url="https://example.com/advisory",
        content_type="vulnerability",
        tags=["cve", "security"],
    )

    assert record.external_id == "CVE-2026-12345"
    assert record.title == "Example vulnerability"
    assert record.content_type == "vulnerability"


def test_default_values_are_generated():
    record = IntelligenceRecord(title="Test intelligence")

    assert record.content_type == "general"
    assert record.verification_status == "unverified"
    assert record.tags == []
    assert record.collected_at.tzinfo is not None
    assert record.collected_at.tzinfo == timezone.utc


def test_records_have_independent_tag_lists():
    first = IntelligenceRecord(title="First")
    second = IntelligenceRecord(title="Second")

    first.tags.append("security")

    assert first.tags == ["security"]
    assert second.tags == []


def test_title_is_required():
    with pytest.raises(ValidationError):
        IntelligenceRecord()


def test_unknown_fields_are_rejected():
    with pytest.raises(ValidationError):
        IntelligenceRecord(
            title="Test",
            unknown_field="not allowed",
        )