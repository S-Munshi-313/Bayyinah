import json
from base64 import b64decode
from hashlib import sha256
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from app.core.config import settings

from test_investigations import confirm, create, local_client

FIXTURE = Path(__file__).resolve().parents[2] / "docs/fixtures/http-headers-demo.json"


def test_automatic_headers_use_controlled_site_and_redact_before_saving(local_client, monkeypatch):
    class Fixture(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "script-src 'nonce-secret'")
            self.send_header("Set-Cookie", "session=secret")
            self.end_headers()

    with ThreadingHTTPServer(("127.0.0.1", 0), Fixture) as site:
        worker = Thread(target=site.serve_forever)
        worker.start()
        try:
            monkeypatch.setattr(settings, "environment", "test")
            monkeypatch.setattr(settings, "http_headers_fixture_port", site.server_port)
            path = create(local_client, "headers-demo.test")
            assert local_client.post(path + "/http-headers/collect", json={}).status_code == 409
            assert confirm(local_client, path).status_code == 200
            other = create(local_client, "other.test")
            assert confirm(local_client, other).status_code == 200
            assert local_client.post(other + "/http-headers/collect", json={}).status_code == 409
            saved = local_client.post(path + "/http-headers/collect", json={})
            assert saved.status_code == 200, saved.text
            row = local_client.get(path + "/report").json()["sections"]["http_headers"]["items"][0]
            proof = local_client.get(row["evidence_href"]).json()
            assert b"secret" not in b64decode(proof["payload_base64"])
            assert row["coverage"] == {"observed": 2, "absent": 4, "unavailable": 0}
            assert any(check["value"] == "[redacted]" for check in row["checks"])
            assert any(check["recommendation"] for check in row["checks"])
        finally:
            site.shutdown()
            worker.join()


def test_header_evidence_intake_and_report(local_client):
    path = create(local_client, "headers-demo.test")
    endpoint = path + "/http-headers"
    payload = FIXTURE.read_bytes()
    record = json.loads(payload)
    assert local_client.post(endpoint, json=record).status_code == 409
    assert confirm(local_client, path, include_subdomains=False).status_code == 200
    assert local_client.post(endpoint, json=record, headers={"Origin": "https://outside.test"}).status_code == 403
    for bad in (
        dict(record, host="other.test"),
        dict(record, status=302, redirect_host="other.test"),
        dict(record, observed_at="2026-12-10"),
        dict(record, headers={"Set-Cookie": "synthetic"}),
        dict(record, headers={"authorization": "synthetic"}),
        dict(record, headers={"X-Frame-Options": "DENY", "x-frame-options": "SAMEORIGIN"}),
        dict(record, body="synthetic"),
    ):
        assert local_client.post(endpoint, json=bad).status_code == 422
    headers = {"Content-Type": "application/json"}
    assert local_client.post(endpoint, content=b" " * 32769, headers=headers).status_code == 413
    saved = local_client.post(endpoint, content=payload, headers=headers).json()
    assert local_client.post(endpoint, content=payload, headers=headers).json() == {
        "evidence_id": saved["evidence_id"], "duplicate": True,
    }
    partial = local_client.post(endpoint, json=dict(record, complete=False, status=302,
                                                  redirect_host="headers-demo.test")).json()
    report = local_client.get(path + "/report?download=true").json()
    rows = {row["id"]: row for row in report["sections"]["http_headers"]["items"]}
    complete = rows[saved["evidence_id"]]
    assert rows[partial["evidence_id"]]["redirect_host"] == "headers-demo.test"
    assert {check["state"] for check in complete["checks"]} == {"observed", "absent"}
    assert complete["coverage_grade"] == "D"
    assert rows[partial["evidence_id"]]["coverage_grade"] is None
    assert {check["state"] for check in rows[partial["evidence_id"]]["checks"]} == {"observed", "unavailable"}
    proof = local_client.get(complete["evidence_href"]).json()
    assert b64decode(proof["payload_base64"]) == payload
    assert proof["payload_sha256"] == sha256(payload).hexdigest()
    assert report["sections"]["findings"]["total"] == 0
    assert local_client.patch(path + "/archive", json={"archived": True}).status_code == 204
    assert local_client.post(endpoint, json=record).status_code == 409
