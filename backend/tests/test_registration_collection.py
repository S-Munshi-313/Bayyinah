from base64 import b64decode
import json
from datetime import datetime, timedelta
from hashlib import sha256
from uuid import uuid4

import httpx
import pytest
import sqlalchemy as sa

from app.api.v1.investigations import domain_records_adapter
from app.connectors.verisign_rdap import VerisignRDAPConnector
from app.core.config import settings
from app.main import app
from app.models.entities import CollectionRun, Source
from app.models.investigations import evidence
from app.services import domain_collection, registration_history
from test_investigations import PREFIX, confirm, create, local_client


@pytest.fixture
def registry(monkeypatch):
    state = {"calls": [], "status": 200, "record": {
        "objectClassName": "domain",
        "ldhName": "EXAMPLE.NET",
        "status": ["active", "client transfer prohibited", "unexpected private text"],
        "events": [
            {"eventAction": "registration", "eventDate": "2020-01-01T00:00:00Z"},
            {"eventAction": "expiration", "eventDate": "2028-01-01T00:00:00Z"},
            {"eventAction": "registrar expiration", "eventDate": "2027-01-01T00:00:00Z"},
        ],
        "entities": [
            {"roles": ["registrar"], "publicIDs": [{"type": "IANA Registrar ID", "identifier": "123"}],
             "vcardArray": ["private-contact"]},
            {"roles": ["registrant"], "vcardArray": ["private@example.test"]},
        ],
        "links": [{"href": "https://unrequested.example.test"}],
    }}

    def respond(request):
        state["calls"].append(str(request.url))
        return httpx.Response(state["status"], json=state["record"],
                              headers={"Content-Type": "application/rdap+json"})

    monkeypatch.setitem(app.dependency_overrides, domain_records_adapter,
                        lambda: VerisignRDAPConnector(httpx.MockTransport(respond)))
    return state


def start(client, path, request_id=None):
    return client.post(path + "/domain-collection?source=rdap",
                       json={"request_id": str(request_id or uuid4())})


def test_registry_extract_is_scoped_typed_and_contact_free(local_client, registry, monkeypatch):
    path = create(local_client, "example.net")
    assert confirm(local_client, path).status_code == 200
    assert start(local_client, path).status_code == 404
    assert registry["calls"] == []
    monkeypatch.setattr(settings, "rdap_collection_enabled", True)
    settings_response = local_client.get(path + "/domain-collection?source=rdap").json()
    assert settings_response["available"]
    assert settings_response["source_label"] == "Verisign RDAP"

    request_id = uuid4()
    response = start(local_client, path, request_id)
    assert response.status_code == 200, response.text
    run = response.json()
    assert run["status"] == "completed"
    assert run["records_collected"] == 6
    assert run["payload_is_extract"]
    assert start(local_client, path, request_id).json() == run
    assert registry["calls"] == ["https://rdap.verisign.com/net/v1/domain/example.net"]
    assert local_client.get(path + "/domain-collection").json()["latest_run"] is None

    stored = local_client.get(f"{path}/evidence/{run['evidence_id']}").json()
    payload = b64decode(stored["payload_base64"])
    assert stored["payload_sha256"] == sha256(payload).hexdigest()
    assert stored["collection"]["run_id"] == run["run_id"]
    assert b"private" not in payload and b"vcard" not in payload and b"unrequested" not in payload
    section = local_client.get(path + "/report").json()["sections"]["registrations"]
    values = {row["field"]: row["value"] for row in section["items"]}
    assert values["registrar_iana_id"] == "123"
    assert values["registry_expires_at"].startswith("2028-")
    assert values["registrar_expires_at"].startswith("2027-")
    assert all(row["evidence_id"] == run["evidence_id"] for row in section["items"])
    assert local_client.get(path + "/findings/").json()["total"] == 0

    assert local_client.patch(path + "/archive", json={"archived": True}).status_code == 204
    assert local_client.post(path + "/permanent-deletion", json={"domain": "example.net"}).status_code == 204
    assert local_client.get(path + "/report").status_code == 404


@pytest.mark.parametrize("domain", ["app.example.net", "example.org"])
def test_registry_never_rewrites_scope_to_parent_domain(local_client, registry, monkeypatch, domain):
    monkeypatch.setattr(settings, "rdap_collection_enabled", True)
    path = create(local_client, domain)
    assert confirm(local_client, path).status_code == 200
    assert not local_client.get(path + "/domain-collection?source=rdap").json()["available"]
    assert start(local_client, path).status_code == 422
    assert registry["calls"] == []


@pytest.mark.parametrize("case, outcome", [("mismatch", "failed"), ("missing", "no_records")])
def test_registry_mismatch_and_empty_results(local_client, registry, monkeypatch, case, outcome):
    monkeypatch.setattr(settings, "rdap_collection_enabled", True)
    path = create(local_client, "example.net")
    assert confirm(local_client, path).status_code == 200
    if case == "mismatch":
        registry["record"]["ldhName"] = "other.net"
    else:
        registry["status"] = 404

    result = start(local_client, path).json()
    assert result["status"] == outcome
    assert result["records_collected"] == 0
    assert local_client.get(path + "/registrations/").json()["total"] == 0
    if case == "missing":
        proof = local_client.get(f"{path}/evidence/{result['evidence_id']}").json()
        assert b64decode(proof["payload_base64"]) == b'{"domain":"example.net","http_status":404}'
    else:
        assert result["evidence_id"] is None


@pytest.mark.parametrize(("field", "values", "expected"), [
    ("status", [" CLient  HOLD ", "active", "ACTIVE"], ["active", "client hold"]),
    ("status", ["unrecognized"], None),
    ("registrar_iana_id", ["00123", "123"], "123"),
    ("registrar_iana_id", ["123", "456"], None),
    ("registered_at", ["2026-01-01T00:00:00.000Z", "2025-12-31T19:00:00-05:00"], "2026-01-01T00:00:00+00:00"),
    ("registered_at", ["2026-01-01"], None),
    ("registered_at", ["2026-01-01T05:00:00"], None),
])
def test_history_normalizes_supported_values(field, values, expected):
    assert registration_history.normalize(field, values) == expected


def test_registration_history_compares_fields_and_preserves_evidence(local_client, registry, monkeypatch):
    clock = [datetime(2026, 12, 6, 9)]
    monkeypatch.setattr(domain_collection, "utc_now", lambda: clock[0])
    monkeypatch.setattr(settings, "rdap_collection_enabled", True)
    path = create(local_client, "example.net")
    assert confirm(local_client, path).status_code == 200

    def report_history(suffix=""):
        return local_client.get(path + "/report" + suffix).json()["registration_comparison"]

    assert report_history()["status"] == "insufficient_evidence"
    previous = start(local_client, path).json()
    first = report_history()
    assert first["status"] == "no_previous_snapshot"
    assert first["previous"] is None
    assert first["current"]["evidence_id"] == previous["evidence_id"]
    assert all(field["status"] == "no_previous_snapshot" for field in first["fields"])

    record = registry["record"]
    record["status"].reverse()
    record["events"][0]["eventDate"] = "2019-12-31T19:00:00.000-05:00"
    record["events"][1]["eventDate"] = "2029-01-01T00:00:00+00:00"
    record["events"].pop()
    record["entities"][0]["publicIDs"][0]["identifier"] = "00456"
    clock[0] += timedelta(seconds=7)
    current = start(local_client, path).json()
    clock[0] += timedelta(seconds=7)
    registry["status"] = 500
    assert start(local_client, path).json()["status"] == "failed"
    clock[0] += timedelta(seconds=7)
    registry["status"] = 404
    assert start(local_client, path).json()["status"] == "no_records"

    calls = len(registry["calls"])
    history = report_history()
    assert history == report_history("?download=true")
    assert len(registry["calls"]) == calls
    assert history["status"] == "changed"
    assert history["source_label"] == "Verisign RDAP"
    for side, run, time in (("previous", previous, "09:00:00"), ("current", current, "09:00:07")):
        snapshot = history[side]
        assert snapshot["evidence_id"] == run["evidence_id"]
        assert snapshot["retrieved_at"] == f"2026-12-06T{time}+00:00"
        proof = local_client.get(snapshot["evidence_href"]).json()
        assert proof["collection"]["run_id"] == run["run_id"]
        assert sha256(b64decode(proof["payload_base64"])).hexdigest() == proof["payload_sha256"]
    fields = {field["field"]: field for field in history["fields"]}
    assert fields["status"]["status"] == fields["registered_at"]["status"] == "unchanged"
    assert fields["status"]["current"] == ["active", "client transfer prohibited"]
    assert fields["registrar_iana_id"] == {
        "field": "registrar_iana_id", "previous": "123", "current": "456", "status": "changed",
    }
    assert fields["registry_expires_at"]["status"] == "changed"
    assert fields["registrar_expires_at"]["status"] == "insufficient_evidence"
    assert fields["registrar_expires_at"]["previous"] is not None
    assert fields["registrar_expires_at"]["current"] is None
    assert local_client.get(path + "/findings/").json()["total"] == 0


def test_registration_history_uses_same_source_and_exact_domain_with_stable_tie_break(
    local_client, db, registry, monkeypatch,
):
    clock = [datetime(2026, 12, 6, 9)]
    monkeypatch.setattr(domain_collection, "utc_now", lambda: clock[0])
    monkeypatch.setattr(settings, "rdap_collection_enabled", True)
    path = create(local_client, "example.net")
    assert confirm(local_client, path).status_code == 200
    registry["record"]["events"].append({"eventAction": "last changed", "eventDate": "2025-01-01T00:00:00Z"})
    runs = []
    for _ in range(4):
        run = start(local_client, path).json()
        assert run["status"] == "completed"
        runs.append(run)
        clock[0] += timedelta(seconds=7)
    previous, mismatched_source, mismatched_domain, current = runs
    original_run = db.get(CollectionRun, previous["run_id"])
    source = db.get(Source, original_run.source_id)
    another_source = Source(name="Other RDAP source", source_type=source.source_type, connector_id=source.connector_id)
    db.add(another_source)
    db.flush()
    db.execute(sa.update(CollectionRun).where(CollectionRun.id == mismatched_source["run_id"])
               .values(source_id=another_source.id))
    wrong = b'{"domain":"other.net","status":["active","client transfer prohibited"]}'
    db.execute(evidence.update().where(evidence.c.id == mismatched_domain["evidence_id"])
               .values(payload_bytes=wrong, payload_sha256=sha256(wrong).hexdigest()))
    db.execute(evidence.update().values(ingested_at=clock[0]))
    db.commit()
    history = local_client.get(path + "/report").json()["registration_comparison"]
    assert history["status"] == "unchanged"
    assert history["current"]["evidence_id"] == current["evidence_id"]
    assert history["previous"]["evidence_id"] == previous["evidence_id"]
    assert all(field["status"] == "unchanged" for field in history["fields"])


def test_import_registration_across_tlds_and_report_conflicts(local_client, db):
    path = create(local_client, "registration-demo.test")
    endpoint = path + "/registrations/import"
    record = {"domain": "REGISTRATION-DEMO.TEST.", "source": "Synthetic WHOIS",
              "observed_at": "2026-12-08T09:00:00Z", "status": ["active"],
              "registrar_name": "Example Registrar", "registrar_iana_id": "0123",
              "registered_at": "2020-01-01T00:00:00Z", "reported_expires_at": "2030-01-01T00:00:00Z",
              "nameservers": ["NS1.EXAMPLE.TEST."], "dnssec_delegation_signed": False}
    assert local_client.post(endpoint, json=record).status_code == 409
    assert confirm(local_client, path).status_code == 200
    for invalid in (dict(record, domain="sub.registration-demo.test"), dict(record, email="private@example.test"),
                    dict(record, observed_at="2026-12-08"), dict(record, status=["active", "ACTIVE"]),
                    dict(record, nameservers=["https://example.test"]), dict(record, dnssec_delegation_signed="false")):
        assert local_client.post(endpoint, json=invalid).status_code == 422
    headers = {"Content-Type": "application/json"}
    assert local_client.post(endpoint, content=b'{"domain":"x","domain":"y"}', headers=headers).status_code == 422
    assert local_client.post(endpoint, content=b" " * 16385, headers=headers).status_code == 413
    payload = json.dumps(record).encode()
    first = local_client.post(endpoint, content=payload, headers=headers)
    assert first.status_code == 200, first.text
    evidence_id = first.json()["evidence_id"]
    assert local_client.post(endpoint, content=payload, headers=headers).json() == {
        "evidence_id": evidence_id, "duplicate": True,
    }
    proof = local_client.get(f"{path}/evidence/{evidence_id}").json()
    assert b64decode(proof["payload_base64"]) == payload
    assert proof["payload_sha256"] == sha256(payload).hexdigest()
    assert local_client.post(endpoint, json=dict(record, source="Earlier WHOIS", registrar_iana_id="999",
                                                 observed_at="2025-12-08T09:00:00Z")).status_code == 200
    assert local_client.post(endpoint, json=dict(record, source="Second synthetic source", registrar_iana_id="456",
                                                 observed_at="2026-12-08T10:00:00+01:00")).status_code == 200
    report = local_client.get(path + "/report?download=true").json()
    fields = {field["field"]: field for field in report["registration_summary"]["fields"]}
    assert fields["registrar_iana_id"]["state"] == "conflicting"
    assert {tuple(claim["values"]) for claim in fields["registrar_iana_id"]["claims"]} == {("123",), ("456",)}
    assert fields["registrar_iana_id"]["claims"][0]["locators"] == ["/registrar_iana_id"]
    assert fields["registered_at"]["derived_days"] > 0
    assert fields["registry_expires_at"]["state"] == "unavailable"
    assert fields["dnssec_delegation_signed"]["claims"][0]["values"] == ["false"]
    assert local_client.get(path + "/findings/").json()["total"] == 0
    assert local_client.patch(path + "/archive", json={"archived": True}).status_code == 204
    assert local_client.post(endpoint, json=record).status_code == 409
    assert local_client.post(path + "/permanent-deletion", json={"domain": "registration-demo.test"}).status_code == 204


def test_rdap_keeps_nameserver_names_and_dnssec_flag_only(local_client, registry, monkeypatch):
    monkeypatch.setattr(settings, "rdap_collection_enabled", True)
    path = create(local_client, "example.net")
    assert confirm(local_client, path).status_code == 200
    registry["record"]["nameservers"] = [{"ldhName": "NS.EXAMPLE.TEST.", "ipAddresses": ["192.0.2.1"]}]
    registry["record"]["secureDNS"] = {"delegationSigned": False, "dsData": [{"digest": "unretained"}]}
    run = start(local_client, path).json()
    proof = local_client.get(f"{path}/evidence/{run['evidence_id']}").json()
    extract = json.loads(b64decode(proof["payload_base64"]))
    assert extract["nameservers"] == ["ns.example.test"]
    assert extract["dnssec_delegation_signed"] is False
    assert "unretained" not in str(extract) and "192.0.2.1" not in str(extract)


def test_registration_import_rolls_back_evidence_if_observation_insert_fails(local_client, db):
    path = create(local_client, "registration-rollback.test")
    assert confirm(local_client, path).status_code == 200
    db.execute(sa.text("""
        CREATE TEMP TRIGGER fail_registration BEFORE INSERT ON registration_observations
        BEGIN SELECT RAISE(ABORT, 'synthetic persistence failure'); END
    """))
    db.commit()
    try:
        with pytest.raises(sa.exc.IntegrityError):
            local_client.post(path + "/registrations/import", json={
                "domain": "registration-rollback.test", "source": "Synthetic WHOIS",
                "observed_at": "2026-12-08T09:00:00Z", "status": ["active"],
            })
        assert local_client.get(path + "/report").json()["sections"]["evidence"]["total"] == 0
    finally:
        db.execute(sa.text("DROP TRIGGER fail_registration"))
        db.commit()
