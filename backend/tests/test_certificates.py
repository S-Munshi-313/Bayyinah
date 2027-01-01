from base64 import b64decode
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

import httpx
import pytest

from app.connectors.cert_spotter import CertSpotterConnector, CertSpotterSubdomainConnector
from app.core.config import settings
from app.services import domain_collection
from app.services import certificates
from test_investigations import confirm, create, local_client

FIXTURE = Path(__file__).resolve().parents[2] / "docs" / "fixtures" / "tls-demo.pem"


def test_subdomain_lookup_checks_scope_and_links_duplicate_names(local_client, monkeypatch):
    monkeypatch.setattr(settings, "cert_spotter_collection_enabled", True)

    def respond(request):
        assert request.url.params["domain"] == "tls-demo.test"
        assert request.url.params["include_subdomains"] == "true"
        return httpx.Response(200, json=[
            {"id": key, "dns_names": ["www.tls-demo.test", "*.tls-demo.test", "nottls-demo.test",
                                      "tls-demo.test", "tls-demo.test.other.test"],
             "not_before": "2026-01-01T00:00:00Z", "not_after": "2030-01-01T00:00:00Z"}
            for key in ("one", "two")
        ])

    class FixtureConnector(CertSpotterSubdomainConnector):
        def __init__(self):
            super().__init__(httpx.MockTransport(respond))

    monkeypatch.setattr(domain_collection, "configured_connector", lambda _: FixtureConnector)
    path = create(local_client, "tls-demo.test")
    assert confirm(local_client, path, include_subdomains=False).status_code == 200
    url = "/domain-collection?source=subdomains"
    availability = local_client.get(path + url).json()
    assert availability["available"] is False
    assert availability["unavailable_reason"] == "The confirmed scope does not include subdomains."
    assert local_client.post(path + url, json={"request_id": str(uuid4())}).status_code == 409
    path = create(local_client, "tls-demo.test")
    assert confirm(local_client, path, include_subdomains=True).status_code == 200
    run = local_client.post(path + url, json={"request_id": str(uuid4())})
    assert run.status_code == 200, run.text
    report = local_client.get(path + "/report?download=true").json()
    result = report["public_subdomains"]
    assert report["public_certificates"] is None
    assert result["names"] == [{"name": "www.tls-demo.test", "locators": ["/issuances/0", "/issuances/1"]}]
    assert local_client.get(path + f"/evidence/{result['evidence_id']}").status_code == 200
    cooldown = local_client.post(path + url, json={"request_id": str(uuid4())})
    assert cooldown.status_code == 429
    assert cooldown.json()["detail"] == "The source is busy. Wait before starting another run."


@pytest.mark.parametrize(("http_status", "run_status"), [(200, "completed"), (429, "failed"), (503, "failed")])
@pytest.mark.parametrize("empty", [False, True])
def test_public_certificate_lookup(local_client, monkeypatch, http_status, run_status, empty):
    path = create(local_client, "tls-demo.test")
    url = path + "/domain-collection?source=certificates"
    monkeypatch.setattr(settings, "cert_spotter_collection_enabled", False)
    assert local_client.post(url, json={"request_id": str(uuid4())}).status_code == 404
    assert confirm(local_client, path).status_code == 200
    monkeypatch.setattr(settings, "cert_spotter_collection_enabled", True)

    def respond(request):
        assert request.url.host == "api.certspotter.com"
        assert request.url.params["domain"] == "tls-demo.test"
        assert request.url.params["include_subdomains"] == request.url.params["match_wildcards"] == "false"
        raw = (FIXTURE.parent / "cert-spotter-demo.json").read_bytes()
        return httpx.Response(http_status, content=b"[]" if empty else raw,
                              headers={"Content-Type": "application/json", "Retry-After": "120"})

    class FixtureConnector(CertSpotterConnector):
        def __init__(self):
            super().__init__(httpx.MockTransport(respond))

    monkeypatch.setattr(domain_collection, "configured_connector", lambda _: FixtureConnector)
    run = local_client.post(url, json={"request_id": str(uuid4())})
    assert run.status_code == 200, run.text
    assert run.json()["status"] == ("no_records" if http_status == 200 and empty else run_status)
    report = local_client.get(path + "/report?download=true").json()
    saved = report["public_certificates"]
    if http_status != 200:
        assert saved is None
        if http_status == 429:
            assert run.json()["retry_not_before"]
    else:
        assert saved["status"] == ("no_records" if empty else "observed")
        proof = local_client.get(path + f"/evidence/{saved['evidence_id']}").json()
        payload = b64decode(proof["payload_base64"])
        assert b"outside.test" not in payload
        assert sha256(payload).hexdigest() == proof["payload_sha256"]
        if not empty:
            assert saved["items"][0]["locator"] == "/issuances/0"
            assert saved["items"][0]["issuer"]["organizationName"] == "Fictional CA"
    assert report["sections"]["findings"]["total"] == 0


def test_certificate_intake_evidence_and_report(local_client, monkeypatch):
    path = create(local_client, "tls-demo.test")
    endpoint = path + "/certificates?source=Synthetic%20certificate"
    payload = FIXTURE.read_bytes()
    body = {"pem": payload.decode("ascii")}
    assert local_client.post(endpoint, json=body).status_code == 409
    assert confirm(local_client, path).status_code == 200
    assert local_client.post(endpoint, json=body, headers={"Origin": "https://outside.test"}).status_code == 403
    for bad in ("broken", body["pem"] * 2, body["pem"] + "-----BEGIN PRIVATE KEY-----"):
        assert local_client.post(endpoint, json={"pem": bad}).status_code == 422
    assert local_client.post(endpoint, json={"pem": "A" * 33000}).status_code == 413
    saved = local_client.post(endpoint, json=body)
    assert saved.status_code == 200, saved.text
    evidence_id = saved.json()["evidence_id"]
    assert local_client.post(endpoint, json=body).json() == {"evidence_id": evidence_id, "duplicate": True}
    for year, expected in ((2025, "not_yet_valid"), (2028, "within_dates"), (2040, "expired")):
        monkeypatch.setattr(certificates, "utc_now", lambda: datetime(year, 1, 1))
        report = local_client.get(path + "/report?download=true").json()
        item, = report["sections"]["certificates"]["items"]
        assert item["validity"] == expected
        assert item["names"] == ["tls-demo.test"]
        assert item["issuer"]["organizationName"] == "Bayyinah Synthetic"
        assert item["source"] == "Synthetic certificate"
        proof = local_client.get(item["evidence_href"]).json()
        assert b64decode(proof["payload_base64"]) == payload
        assert proof["payload_sha256"] == sha256(payload).hexdigest()
        assert report["sections"]["findings"]["total"] == 0
    other = create(local_client, "unrelated.test")
    assert confirm(local_client, other).status_code == 200
    assert local_client.post(other + "/certificates?source=Fixture", json=body).status_code == 422
    assert local_client.patch(path + "/archive", json={"archived": True}).status_code == 204
    assert local_client.post(endpoint, json=body).status_code == 409
    assert local_client.post(path + "/permanent-deletion", json={"domain": "tls-demo.test"}).status_code == 204
    assert local_client.get(path + f"/evidence/{evidence_id}").status_code == 404
