from base64 import b64decode
from datetime import timedelta
from hashlib import sha256
from uuid import uuid4

import httpx
import pytest
import sqlalchemy as sa

from app.api.v1.investigations import domain_records_adapter
from app.connectors.google_dns import GoogleDNSConnector, RECORD_TYPES, parse_response
from app.core.config import settings
from app.main import app
from app.models.investigations import relationships
from app.services import domain_collection
from test_investigations import confirm, create, local_client  # Published local API test fixture


class TrackedResolver:
    def __init__(self):
        self.calls = 0
        self.record_type = "NS"
        self.status = 200
        self.timeout = False
        self.answer = {
            "Status": 0,
            "Question": [{"name": "example.test.", "type": 2}],
            "Answer": [{"name": "example.test.", "type": 2, "TTL": 60, "data": "ns.provider.test."}],
        }

    def respond(self, request):
        self.calls += 1
        assert request.url.host == "dns.google"
        assert dict(request.url.params) == {"name": "example.test", "type": self.record_type, "edns_client_subnet": "0.0.0.0/0"}
        if self.timeout:
            raise httpx.ReadTimeout("Synthetic timeout", request=request)
        return httpx.Response(self.status, json=self.answer, headers={"Retry-After": "120"} if self.status == 429 else {})


@pytest.fixture
def resolver(monkeypatch):
    mock = TrackedResolver()
    monkeypatch.setitem(app.dependency_overrides, domain_records_adapter,
                        lambda: GoogleDNSConnector(httpx.MockTransport(mock.respond)))
    return mock


def start(client, path, request_id=None, **extra):
    return client.post(path + "/domain-collection", json={"request_id": str(request_id or uuid4()), **extra})


@pytest.mark.parametrize(("kind", "rdata", "object_value"), [
    ("A", "192.0.2.10", "192.0.2.10"),
    ("AAAA", "2001:0db8::10", "2001:db8::10"),
    ("MX", "10 mail.example.test.", "mail.example.test"),
    ("MX", "0 .", "."),
    ("CNAME", "alias.example.test.", "alias.example.test"),
])
def test_dns_supported_records_retain_scoped_answers(local_client, resolver, monkeypatch, kind, rdata, object_value):
    monkeypatch.setattr(settings, "domain_collection_enabled", True)
    path = create(local_client)
    assert confirm(local_client, path).status_code == 200
    resolver.record_type = kind
    code = RECORD_TYPES[kind]
    resolver.answer["Question"][0]["type"] = code
    resolver.answer["Answer"] = [
        {"name": "other.test.", "type": 1, "TTL": 60, "data": "192.0.2.88"},
        {"name": "example.test.", "type": code, "TTL": 60, "data": rdata},
    ]
    endpoint = path + "/domain-collection?record_type="
    assert local_client.post(endpoint + "ANY", json={"request_id": str(uuid4())}).status_code == 422
    run = local_client.post(endpoint + kind, json={"request_id": str(uuid4())}).json()
    assert run["status"] == "completed", run
    report = local_client.get(path + "/report?download=true").json()
    record = next(row for row in report["dns_records"] if row["record_type"] == kind)
    assert record["status"] == "observed" and record["evidence_id"] == run["evidence_id"]
    assert record["answers"] == [{"value": rdata, "ttl": 60, "locator": "/Answer/0"}]
    assert sum(row["status"] == "no_saved_result" for row in report["dns_records"]) == 4
    assert report["sections"]["observations"]["items"][0]["object"] == object_value
    assert report["sections"]["findings"]["total"] == 0
    evidence = local_client.get(path + f"/evidence/{run['evidence_id']}").json()
    payload = b64decode(evidence["payload_base64"])
    assert b"192.0.2.88" not in payload and sha256(payload).hexdigest() == evidence["payload_sha256"]


@pytest.mark.parametrize(("kind", "rdata"), [("A", "2001:db8::1"), ("AAAA", "fe80::1%eth0"),
                                               ("MX", "65536 mail.test."), ("CNAME", "https://other.test")])
def test_dns_malformed_rdata_is_rejected(kind, rdata):
    code = RECORD_TYPES[kind]
    fixture = {"Status": 0, "Question": [{"name": "example.test", "type": code}],
               "Answer": [{"name": "example.test", "type": code, "TTL": 1, "data": rdata}]}
    with pytest.raises(ValueError):
        parse_response(httpx.Response(200, json=fixture).content, "example.test", kind)


def test_opt_in_and_scope_keep_request_fixed(local_client, resolver, monkeypatch):
    monkeypatch.setattr(settings, "domain_collection_enabled", False)
    path = create(local_client)
    assert start(local_client, path).status_code == 404
    monkeypatch.setattr(settings, "domain_collection_enabled", True)
    assert start(local_client, path).status_code == 409
    assert confirm(local_client, path).status_code == 200
    assert start(local_client, path, domain="different.test").status_code == 422
    assert local_client.post(path + "/domain-collection", json={"request_id": str(uuid4())},
                             headers={"Origin": "http://outside.test"}).status_code == 403
    assert local_client.patch(path + "/archive", json={"archived": True}).status_code == 204
    assert start(local_client, path).status_code == 409
    assert resolver.calls == 0


def test_lookup_preserves_original_and_chains_observation(local_client, resolver, monkeypatch, db):
    monkeypatch.setattr(settings, "domain_collection_enabled", True)
    path = create(local_client)
    assert confirm(local_client, path).status_code == 200
    initial = local_client.get(path + "/domain-collection").json()
    assert initial["available"] and initial["source_label"] == "Google Public DNS"
    key = uuid4()
    response = start(local_client, path, key)
    assert response.status_code == 200, response.text
    run = response.json()
    assert run["status"] == "completed"
    assert run["records_collected"] == 1
    assert start(local_client, path, key).json() == run
    assert start(local_client, path).status_code == 429
    assert resolver.calls == 1

    proof = local_client.get(f"{path}/evidence/{run['evidence_id']}").json()
    raw = b64decode(proof["payload_base64"])
    assert raw == httpx.Response(200, json=resolver.answer).content
    assert proof["payload_sha256"] == sha256(raw).hexdigest()
    assert proof["collection"]["run_id"] == run["run_id"]
    assert proof["collection"]["source_id"] > 0
    assert proof["collection"]["payload_is_extract"] is False

    report = local_client.get(path + "/report").json()
    assert report["latest_domain_run"]["run_id"] == run["run_id"]
    observation, = report["sections"]["observations"]["items"]
    assert observation["predicate"] == "has_nameserver"
    assert observation["subject"] == "example.test"
    assert observation["object"] == "ns.provider.test"
    assert observation["evidence_locator"] == "/Answer/0"
    assert observation["evidence_id"] == run["evidence_id"]
    assert db.scalar(sa.select(relationships.c.relationship_type).where(
        relationships.c.source_observation_id == observation["id"],
    )) == "has_nameserver"
    assert report["sections"]["findings"]["total"] == 0


@pytest.mark.parametrize("case", ["empty", "mismatch", "timeout", "limit", "oversize", "unexpected"])
def test_provider_outcomes(local_client, resolver, monkeypatch, case):
    monkeypatch.setattr(settings, "domain_collection_enabled", True)
    path = create(local_client)
    assert confirm(local_client, path).status_code == 200
    if case == "empty":
        resolver.answer.pop("Answer")
        resolver.answer["Authority"] = [{"data": "private-mailbox"}]
        resolver.answer["Status"] = 3
    elif case == "mismatch":
        resolver.answer["Question"][0]["name"] = "another.test."
    elif case == "timeout":
        resolver.timeout = True
    elif case == "limit":
        resolver.status = 429
    elif case == "oversize":
        monkeypatch.setattr(settings, "evidence_max_bytes", 5)
    elif case == "unexpected":
        resolver.answer["Answer"][0]["data"] = "unexpected@example.test"

    response = start(local_client, path)
    assert response.status_code == 200
    result = response.json()
    assert result["status"] == ("no_records" if case == "empty" else "failed")
    assert result["records_collected"] == 0
    assert local_client.get(path + "/observations/").json()["total"] == 0
    if case == "empty":
        proof = local_client.get(f"{path}/evidence/{result['evidence_id']}").json()
        assert proof["collection"]["payload_is_extract"]
        assert b"private-mailbox" not in b64decode(proof["payload_base64"])
    else:
        assert result["evidence_id"] is None
    if case in {"timeout", "limit"}:
        assert ("timed out" if case == "timeout" else "rate limiting") in result["error_message"]
    if case == "limit":
        now = domain_collection.utc_now()
        monkeypatch.setattr(domain_collection, "utc_now", lambda: now + timedelta(seconds=90))
        assert start(local_client, path).status_code == 429
        assert resolver.calls == 1


def test_refresh_creates_another_run_after_rate_window(local_client, resolver, monkeypatch):
    monkeypatch.setattr(settings, "domain_collection_enabled", True)
    path = create(local_client)
    assert confirm(local_client, path).status_code == 200
    first = start(local_client, path).json()
    now = domain_collection.utc_now()
    monkeypatch.setattr(domain_collection, "utc_now", lambda: now + timedelta(seconds=7))
    second = start(local_client, path).json()
    assert second["run_id"] != first["run_id"]
    assert second["evidence_id"] != first["evidence_id"]

def test_duplicate_start_while_provider_is_running_uses_one_run(tmp_path, monkeypatch):
    import asyncio

    from sqlalchemy.orm import Session

    from app.db.base import Base
    from app.db.sqlite import enable_sqlite_foreign_keys
    from app.models.investigations import investigations
    from app.services import investigations as service
    from test_investigations import CONFIRMATION

    monkeypatch.setattr(settings, "domain_collection_enabled", True)
    engine = sa.create_engine(sa.URL.create("sqlite", database=str(tmp_path / "domain-runs.db")))
    enable_sqlite_foreign_keys(engine)
    Base.metadata.create_all(engine)
    with Session(engine) as db, db.begin():
        investigation_id = service.insert_row(
            db, investigations, root_domain="example.test", status="draft", created_at=service.utc_now(),
        )
        service.confirm_scope(db, investigation_id, CONFIRMATION)

    async def verify():
        entered = asyncio.Event()
        release = asyncio.Event()
        resolver = TrackedResolver()

        async def blocked(request):
            entered.set()
            await release.wait()
            return resolver.respond(request)

        adapter = GoogleDNSConnector(httpx.MockTransport(blocked))
        request_id = str(uuid4())
        with Session(engine) as first_db, Session(engine) as second_db:
            first = asyncio.create_task(domain_collection.start_domain_collection(
                first_db, investigation_id, request_id, adapter,
            ))
            try:
                await asyncio.wait_for(entered.wait(), timeout=2)
                repeat = await domain_collection.start_domain_collection(
                    second_db, investigation_id, request_id, adapter,
                )
                assert repeat["status"] == "running"
            finally:
                release.set()
                completed = await first
        assert completed["status"] == "completed"
        assert completed["run_id"] == repeat["run_id"]
        assert resolver.calls == 1

    try:
        asyncio.run(verify())
    finally:
        engine.dispose()

def test_report_compares_saved_nameserver_answers_and_ignores_empty_runs(local_client, resolver, monkeypatch):
    monkeypatch.setattr(settings, "domain_collection_enabled", True)
    path = create(local_client)
    assert confirm(local_client, path).status_code == 200
    first = start(local_client, path).json()
    assert local_client.get(path + "/report").json()["nameserver_comparison"] is None

    now = domain_collection.utc_now()
    monkeypatch.setattr(domain_collection, "utc_now", lambda: now + timedelta(seconds=7))
    resolver.answer["Answer"][0]["data"] = "ns.replacement.test."
    second = start(local_client, path).json()
    monkeypatch.setattr(domain_collection, "utc_now", lambda: now + timedelta(seconds=14))
    resolver.answer.pop("Answer")
    assert start(local_client, path).json()["status"] == "no_records"

    report = local_client.get(path + "/report").json()
    change = report["nameserver_comparison"]
    assert change["previous"]["evidence_id"] == first["evidence_id"]
    assert change["current"]["evidence_id"] == second["evidence_id"]
    assert change["added"] == ["ns.replacement.test"]
    assert change["removed"] == ["ns.provider.test"]
    assert report["sections"]["findings"]["total"] == 0
    assert resolver.calls == 3
