from datetime import datetime, timedelta, timezone
from app.models.entities import CollectionRun, Source
from fastapi.testclient import TestClient

from app.api.v1 import collections as collections_api
from app.connectors.records import IntelligenceRecord
from app.main import app
from app.services.collection import (
    CollectionConfigurationError,
    CollectionConnectorNotFoundError,
    CollectionExecutionError,
)


def test_collection_endpoint_returns_records(client, monkeypatch):
    async def mock_collect_and_persist_intelligence(
        db,
        source_id,
        config,
    ):
        return {
            "run_id": 1,
            "source_id": 1,
            "connector_name": "NVD",
            "records_collected": 1,
            "records_created": 1,
            "records_updated": 0,
            "records": [
                IntelligenceRecord(
                    external_id="CVE-2026-12345",
                    title="Example vulnerability",
                    content="Example description.",
                    content_type="vulnerability",
                )
            ],
        }

    monkeypatch.setattr(
        collections_api,
        "collect_and_persist_intelligence",
        mock_collect_and_persist_intelligence,
    )

    response = client.post(
        "/api/v1/collections/",
        json={
            "source_id": 1,
            "config": {
                "cve_id": "CVE-2026-12345",
            },
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["run_id"] == 1
    assert data["source_id"] == 1
    assert data["connector_name"] == "NVD"
    assert data["records_collected"] == 1
    assert data["records_created"] == 1
    assert data["records_updated"] == 0
    assert data["records"][0]["external_id"] == "CVE-2026-12345"


def test_collection_endpoint_handles_unknown_connector(
    client,
    monkeypatch,
):
    async def mock_collect_and_persist_intelligence(
        db,
        source_id,
        config,
    ):
        raise CollectionConnectorNotFoundError(
            "Connector not available."
        )

    monkeypatch.setattr(
        collections_api,
        "collect_and_persist_intelligence",
        mock_collect_and_persist_intelligence,
    )

    response = client.post(
        "/api/v1/collections/",
        json={
            "source_id": 1,
            "config": {},
        },
    )

    assert response.status_code == 404


def test_collection_endpoint_handles_execution_failure(
    client,
    monkeypatch,
):
    async def mock_collect_and_persist_intelligence(
        db,
        source_id,
        config,
    ):
        raise CollectionExecutionError("Internal test error.")

    monkeypatch.setattr(
        collections_api,
        "collect_and_persist_intelligence",
        mock_collect_and_persist_intelligence,
    )

    response = client.post(
        "/api/v1/collections/",
        json={
            "source_id": 1,
            "config": {
                "cve_id": "CVE-2026-12345",
            },
        },
    )

    assert response.status_code == 502
    assert "Internal test error" not in response.text


def test_collection_endpoint_handles_invalid_configuration(
    client,
    monkeypatch,
):
    async def mock_collect_and_persist_intelligence(
        db,
        source_id,
        config,
    ):
        raise CollectionConfigurationError(
            "Invalid configuration."
        )

    monkeypatch.setattr(
        collections_api,
        "collect_and_persist_intelligence",
        mock_collect_and_persist_intelligence,
    )

    response = client.post(
        "/api/v1/collections/",
        json={
            "source_id": 1,
            "config": {},
        },
    )

    assert response.status_code == 422


def test_collection_endpoint_validates_request(client):
    response = client.post(
        "/api/v1/collections/",
        json={
            "source_id": 1,
            "unexpected_field": True,
        },
    )

    assert response.status_code == 422


def _create_test_source(db, name="Test Source"):
    source = Source(
        name=name,
        source_type="test",
        base_url="https://example.com",
        is_active=True,
    )
    db.add(source)
    db.commit()
    db.refresh(source)
    return source


def _create_test_run(db, source_id, started_at, status="completed"):
    run = CollectionRun(
        source_id=source_id,
        status=status,
        started_at=started_at,
        finished_at=started_at + timedelta(minutes=1),
        records_collected=1,
        error_message=None,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def test_collection_history_returns_runs_newest_first(client, db):
    source = _create_test_source(db)
    now = datetime.now(timezone.utc)

    older_run = _create_test_run(
        db, source.id, now - timedelta(hours=1)
    )
    newer_run = _create_test_run(
        db, source.id, now
    )

    response = client.get("/api/v1/collections/")

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 2
    assert len(data["runs"]) == 2
    assert data["runs"][0]["run_id"] == newer_run.id
    assert data["runs"][1]["run_id"] == older_run.id


def test_collection_history_supports_pagination(client, db):
    source = _create_test_source(db)
    now = datetime.now(timezone.utc)

    _create_test_run(db, source.id, now - timedelta(hours=2))
    _create_test_run(db, source.id, now - timedelta(hours=1))
    newest_run = _create_test_run(db, source.id, now)

    response = client.get(
        "/api/v1/collections/?skip=0&limit=1"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 3
    assert data["skip"] == 0
    assert data["limit"] == 1
    assert len(data["runs"]) == 1
    assert data["runs"][0]["run_id"] == newest_run.id


def test_collection_history_filters_by_source(client, db):
    now = datetime.now(timezone.utc)

    first_source = _create_test_source(db, "First Source")
    second_source = _create_test_source(db, "Second Source")

    first_run = _create_test_run(
        db, first_source.id, now
    )
    _create_test_run(
        db, second_source.id, now
    )

    response = client.get(
        f"/api/v1/collections/?source_id={first_source.id}"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert len(data["runs"]) == 1
    assert data["runs"][0]["run_id"] == first_run.id
    assert data["runs"][0]["source_id"] == first_source.id


def test_collection_history_returns_empty_list(client):
    response = client.get("/api/v1/collections/")

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 0
    assert data["runs"] == []
