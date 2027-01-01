import json
from base64 import b64decode
from hashlib import sha256
from pathlib import Path

from app.core.config import settings
from test_investigations import confirm, create, local_client

FIXTURE = Path(__file__).resolve().parents[2] / "docs/fixtures/network-evidence-demo.json"


def test_fixture_domain_does_not_implicitly_enable_collection(local_client, monkeypatch):
    monkeypatch.setattr(settings, "network_evidence_file", None)
    monkeypatch.setattr(settings, "network_evidence_domain", None)
    path = create(local_client, "network-demo.test")
    endpoint = path + "/network-evidence/collect"
    assert local_client.post(endpoint, json={}).status_code == 409
    assert confirm(local_client, path).status_code == 200
    assert local_client.post(endpoint, json={}).status_code == 409
    report = local_client.get(path + "/report?download=true").json()
    assert report["sections"]["network_evidence"]["total"] == 0


def test_process_configured_network_record(local_client, monkeypatch, tmp_path):
    configured_file = tmp_path / "record.json"
    monkeypatch.setattr(settings, "network_evidence_file", str(configured_file))
    monkeypatch.setattr(settings, "network_evidence_domain", "network-demo.test")
    path = create(local_client, "network-demo.test")
    endpoint = path + "/network-evidence/collect"
    assert local_client.post(endpoint, json={}).status_code == 409

    assert confirm(local_client, path, include_subdomains=False).status_code == 200
    assert local_client.post(endpoint, json={}).status_code == 503
    original = FIXTURE.read_bytes()
    document = json.loads(original)
    document["records"][0]["host"] = "sub.network-demo.test"
    configured_file.write_text(json.dumps(document))
    assert local_client.post(endpoint, json={}).status_code == 422
    configured_file.write_bytes(b" " * 65537)
    assert local_client.post(endpoint, json={}).status_code == 413
    configured_file.write_bytes(original)
    saved = local_client.post(endpoint, json={})
    assert saved.status_code == 200, saved.text
    assert local_client.post(endpoint, json={}).json() == {
        "evidence_id": saved.json()["evidence_id"], "duplicate": True,
    }
    document = json.loads(original)
    document["observed_at"] = "2026-12-10T09:00:00Z"
    document["records"][0]["state"] = "closed"
    configured_file.write_text(json.dumps(document))
    assert local_client.post(endpoint, json={}).status_code == 200
    report = local_client.get(path + "/report?download=true").json()
    newer, older = report["sections"]["network_evidence"]["items"]
    assert [row["ports"][0]["state"] for row in (newer, older)] == ["closed", "open"]
    assert older["basis"] == "reported" and older["ports"][0]["locator"] == "/records/0"
    proof = local_client.get(older["evidence_href"]).json()
    assert b64decode(proof["payload_base64"]) == original
    assert proof["payload_sha256"] == sha256(original).hexdigest()
    assert report["sections"]["findings"]["total"] == 0
    assert local_client.patch(path + "/archive", json={"archived": True}).status_code == 204
    assert local_client.post(endpoint, json={}).status_code == 409


def test_process_nmap_lab_evidence(local_client, monkeypatch, tmp_path):
    original = FIXTURE.with_name("network-evidence-lab.xml").read_bytes()
    source = tmp_path / "lab.xml"
    monkeypatch.setattr(settings, "network_evidence_file", str(source))
    monkeypatch.setattr(settings, "network_evidence_domain", "network-demo.test")
    path = create(local_client, "network-demo.test")
    assert confirm(local_client, path, include_subdomains=False).status_code == 200
    endpoint = path + "/network-evidence/collect"
    for rejected in (
        original.replace(b"network-demo.test", b"outside.test"),
        original.replace(b"<!DOCTYPE nmaprun>", b'<!DOCTYPE nmaprun [<!ENTITY x "test">]>'),
        original.replace(b"</ports>", b'<script id="secret"/></ports>'),
    ):
        source.write_bytes(rejected)
        assert local_client.post(endpoint, json={}).status_code == 422
    source.write_bytes(original)
    saved = local_client.post(endpoint, json={})
    assert saved.status_code == 200, saved.text
    item, = local_client.get(path + "/report?download=true").json()["sections"]["network_evidence"]["items"]
    assert item["format"] == "nmap_xml"
    assert item["ports"][0]["version"] == "1.2.3"
    assert item["ports"][1]["state"] == "open|filtered"
    proof = local_client.get(item["evidence_href"]).json()
    assert proof["media_type"] == "application/xml"
    assert b64decode(proof["payload_base64"]) == original
    assert proof["payload_sha256"] == sha256(original).hexdigest()
