import asyncio
import json
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from unittest.mock import AsyncMock

import httpx
import sqlalchemy as sa
import pytest

from app.connectors.nvd import NVDConnector
from app.core.config import settings
from app.models.advisory_sync import advisory_revisions, sync_pages
from app.models.entities import Connector, Source
from app.services import advisory_sync

ORIGIN = "http://127.0.0.1"
URL = ORIGIN + "/api/v1/advisory-sync"


@pytest.fixture
def sync_fixture(client, db, monkeypatch):
    client._transport.client = ("127.0.0.1", 12345)
    connector = Connector(name="nvd", enabled=True)
    db.add(Source(name="NVD", source_type="public_api", connector=connector, is_active=True))
    db.commit()
    monkeypatch.setattr(settings, "nvd_advisory_collection_enabled", True)
    monkeypatch.setattr(advisory_sync, "PAGE_SIZE", 2)
    clock = [datetime(2026, 1, 1, 12)]
    monkeypatch.setattr(advisory_sync, "now_utc", lambda: clock[0])
    fetch = AsyncMock()
    monkeypatch.setattr(NVDConnector, "fetch_update_page", fetch)
    return clock, fetch


def cve(number, modified="2026-01-01T11:50:00", state="Analyzed"):
    return {"cve": {
        "id": f"CVE-2099-{number:04d}", "published": "2025-12-31T00:00:00",
        "lastModified": modified, "vulnStatus": state,
    }}


def page(offset, total, *entries):
    return json.dumps({
        "startIndex": offset, "totalResults": total, "vulnerabilities": list(entries),
    }).encode()


def test_sync_resumes_preserves_revisions_and_verifies_original_bytes(client, db, sync_fixture):
    clock, fetch = sync_fixture
    original = page(0, 3, cve(1), cve(2))
    fetch.return_value = original
    first = client.post(URL, json={})
    assert first.status_code == 200, first.text
    assert first.json()["next_offset"] == 2
    assert first.json()["revisions"] == 2
    assert client.post(URL, json={}).status_code == 429
    fetch.assert_awaited_once()

    clock[0] += timedelta(seconds=31)
    fetch.return_value = page(2, 3, {"cve": {}})
    assert client.post(URL, json={}).status_code == 502
    assert client.get(URL).json()["next_offset"] == 2
    assert db.scalar(sa.select(sa.func.count()).select_from(sync_pages)) == 1

    clock[0] += timedelta(seconds=31)
    fetch.return_value = page(2, 3, cve(3))
    done = client.post(URL, json={}).json()
    assert done["completed_through"] == "2026-01-01T11:55:00Z"
    assert done["revisions"] == 3
    assert fetch.await_args.args[2] == 2

    clock[0] += timedelta(minutes=15)
    updated = cve(2, "2026-01-01T12:00:00", "Modified")
    fetch.return_value = page(0, 2, cve(1), updated)
    assert client.post(URL, json={}).json()["revisions"] == 4
    assert fetch.await_args.args[0].isoformat() == "2026-01-01T11:45:00+00:00"
    original_page = db.execute(sa.select(sync_pages).where(
        sync_pages.c.sha256 == sha256(original).hexdigest(),
    )).mappings().one()
    evidence_url = URL + f"/pages/{original_page.id}"
    assert client.get(evidence_url).content == original
    assert set(db.scalars(sa.select(advisory_revisions.c.status).where(
        advisory_revisions.c.cve_id == "CVE-2099-0002",
    ))) == {"Analyzed", "Modified"}
    db.execute(sync_pages.update().where(sync_pages.c.id == original_page.id).values(payload=b"corrupt"))
    db.commit()
    assert client.get(evidence_url).status_code == 409


def test_sync_blocks_cross_origin_and_disabled_source(client, sync_fixture, monkeypatch):
    _, fetch = sync_fixture
    assert client.post(URL, json={}, headers={"Origin": "https://example.test"}).status_code == 403
    monkeypatch.setattr(settings, "nvd_advisory_collection_enabled", False)
    assert client.get(URL, headers={"Sec-Fetch-Site": "same-origin"}).json()["enabled"] is False
    assert client.post(URL, json={}).status_code == 409
    fetch.assert_not_awaited()


def test_sync_handles_rate_limit_and_changed_provider_total(client, sync_fixture):
    clock, fetch = sync_fixture
    fetch.return_value = page(0, 3, cve(1), cve(2))
    assert client.post(URL, json={}).status_code == 200
    clock[0] += timedelta(seconds=31)
    response = httpx.Response(429, request=httpx.Request("GET", "https://services.nvd.nist.gov"))
    fetch.side_effect = httpx.HTTPStatusError("Rate limited", request=response.request, response=response)
    assert client.post(URL, json={}).status_code == 429
    assert client.get(URL).json()["next_offset"] == 2
    clock[0] += timedelta(seconds=61)
    fetch.side_effect = None
    fetch.return_value = page(2, 2)
    result = client.post(URL, json={}).json()
    assert result["next_offset"] == 0
    assert result["completed_through"] is None
    assert "restarts" in result["error"]


def test_nvd_update_fetch_uses_fixed_endpoint_and_bounds():
    def respond(request):
        assert request.url.host == "services.nvd.nist.gov"
        assert request.url.path == "/rest/json/cves/2.0"
        assert dict(request.url.params) == {
            "lastModStartDate": "2026-01-01T00:00:00.000+00:00",
            "lastModEndDate": "2026-01-02T00:00:00.000+00:00",
            "startIndex": "50", "resultsPerPage": "50",
        }
        return httpx.Response(200, content=b'{"large":true}', headers={"Content-Type": "application/json"})

    connector = NVDConnector(transport=httpx.MockTransport(respond))
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    with pytest.raises(ValueError, match="evidence limit"):
        asyncio.run(connector.fetch_update_page(start, start + timedelta(days=1), 50, 50, 5))
