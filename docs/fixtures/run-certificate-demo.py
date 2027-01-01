"""Run the certificate workspace against a fictional, offline issuer response."""
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]


def serve():
    import httpx
    import uvicorn

    sys.path.insert(0, str(ROOT / "backend"))
    from app.connectors.cert_spotter import CertSpotterConnector, CertSpotterSubdomainConnector
    from app.db.session import SessionLocal
    from app.main import app
    from app.services import domain_collection
    from app.services.investigations import confirm_scope, create_draft

    payload = Path(__file__).with_name("cert-spotter-demo.json").read_bytes()
    scenarios = {"tls-demo.test": (200, payload), "tls-empty.test": (200, b"[]"),
                 "tls-failure.test": (503, b"")}
    with SessionLocal.begin() as db:
        for domain in scenarios:
            case = create_draft(db, domain)
            confirm_scope(db, case, {"include_subdomains": domain == "tls-demo.test", "operator_label": "Synthetic tester",
                                     "authorization_reference": "Fictional offline certificate fixture"})
            print(f"http://127.0.0.1:8004/workspace/?investigation={case}&section=certificates", flush=True)

    def respond(request):
        status, content = scenarios.get(request.url.params.get("domain"), (404, b""))
        return httpx.Response(status, content=content, headers={"Content-Type": "application/json"})

    class FixtureConnector(CertSpotterConnector):
        source_label = "Synthetic certificate fixture"
        privacy_url = ""

        def __init__(self):
            super().__init__(httpx.MockTransport(respond))

    class FixtureSubdomainConnector(CertSpotterSubdomainConnector):
        source_label = "Synthetic certificate fixture"
        privacy_url = ""

        def __init__(self):
            super().__init__(httpx.MockTransport(respond))

    configured = domain_collection.configured_connector
    domain_collection.configured_connector = lambda provider="dns": (
        FixtureSubdomainConnector if provider == "subdomains" else
        FixtureConnector if provider == "certificates" else configured(provider)
    )
    uvicorn.run(app, host="127.0.0.1", port=8004, proxy_headers=False)


if __name__ == "__main__":
    os.chdir(ROOT)
    with TemporaryDirectory(prefix="bayyinah-cert-demo-") as temp:
        os.environ.update(DATABASE_URL="sqlite:///" + (Path(temp) / "demo.db").as_posix(),
                          ENVIRONMENT="development", DOMAIN_COLLECTION_ENABLED="false",
                          RDAP_COLLECTION_ENABLED="false", CERT_SPOTTER_COLLECTION_ENABLED="true",
                          NVD_ADVISORY_COLLECTION_ENABLED="false")
        subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
        serve()
