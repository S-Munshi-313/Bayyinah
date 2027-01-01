from uuid import uuid4

import pytest
import sqlalchemy as sa

from app.core.config import settings
from app.models.advisories import investigation_advisory_runs
from app.models.domain_runs import domain_runs
from app.models.entities import CollectionRun
from app.services.investigations import utc_now
from test_domain_collection import resolver, start
from test_investigations import (
    PREFIX, confirm, create, ingest, inventory_payload, local_client,
    nvd_response, nvd_source, post_advisory, post_inventory,
)

SAME_ORIGIN = {"Origin": "http://localhost", "Sec-Fetch-Site": "same-origin"}


def delete(client, path, domain="example.test", headers=SAME_ORIGIN):
    return client.post(path + "/permanent-deletion", headers=headers, json={"domain": domain})


def test_permanent_delete_removes_only_the_archived_case(
    local_client, db, nvd_source, nvd_response, resolver, monkeypatch,
):
    monkeypatch.setattr(settings, "fixture_ingestion_enabled", True)
    monkeypatch.setattr(settings, "domain_collection_enabled", True)
    other = create(local_client, "other.test")
    assert confirm(local_client, other).status_code == 200

    path = create(local_client)
    assert confirm(local_client, path).status_code == 200
    assert ingest(local_client, path).status_code == 200
    assert ingest(local_client, path, "dns-second").status_code == 200
    assert post_inventory(local_client, path, str(uuid4()), inventory_payload()).status_code == 200
    domain_run = start(local_client, path).json()
    advisory = post_advisory(local_client, path, nvd_source, str(uuid4())).json()

    with db.begin():
        legacy = CollectionRun(source_id=nvd_source, status="completed")
        db.add(legacy)
        db.flush()
        legacy_id = legacy.id

    assert delete(local_client, path).status_code == 409
    assert local_client.patch(path + "/archive", json={"archived": True}).status_code == 204
    assert delete(local_client, path, "Example.TEST").status_code == 422
    assert delete(local_client, path, headers={"Origin": "http://outside.test"}).status_code == 403
    before = local_client.get(path + "/report").json()
    assert before["sections"]["findings"]["total"] == 1
    assert delete(local_client, path).status_code == 204
    assert local_client.get(path + "/report").status_code == 404
    assert local_client.get(f"{path}/evidence/{domain_run['evidence_id']}").status_code == 404
    assert local_client.get(PREFIX + "/?archived=true").json()["total"] == 0
    assert local_client.get(other + "/report").status_code == 200

    history = local_client.get("/api/v1/collections/").json()
    remaining_ids = {item["run_id"] for item in history["runs"]}
    assert legacy_id in remaining_ids
    assert domain_run["run_id"] not in remaining_ids
    assert advisory["collection_run_id"] not in remaining_ids
    assert local_client.get(f"/api/v1/sources/{nvd_source}").status_code == 200

    new_path = create(local_client)
    assert new_path != path
    assert local_client.get(path).status_code == 404


@pytest.mark.parametrize("table", [domain_runs, investigation_advisory_runs])
def test_running_collection_blocks_permanent_delete(local_client, db, nvd_source, table):
    path = create(local_client)
    assert confirm(local_client, path).status_code == 200
    assert local_client.patch(path + "/archive", json={"archived": True}).status_code == 204
    with db.begin():
        run = CollectionRun(source_id=nvd_source, status="running", started_at=utc_now())
        db.add(run)
        db.flush()
        values = {"run_id": run.id, "investigation_id": int(path.rsplit("/", 1)[1])}
        if table is domain_runs:
            values["request_id"] = str(uuid4())
        db.execute(sa.insert(table).values(**values))

    response = delete(local_client, path)
    assert response.status_code == 409
    assert "active collection" in response.json()["detail"]
    assert local_client.get(path + "/report").status_code == 200


def test_draft_deletion_also_retires_id(local_client):
    path = create(local_client)
    created_at = local_client.get(path).json()["created_at"]
    assert local_client.delete(path, headers={"If-Match": '"' + created_at + '"'}).status_code == 204
    assert create(local_client) != path
    assert local_client.get(path).status_code == 404
