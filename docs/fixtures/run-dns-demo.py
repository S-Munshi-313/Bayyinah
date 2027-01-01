"""Run an offline DNS workspace on port 8002 with a disposable database."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]


def serve(port):
    import httpx
    import uvicorn

    sys.path.insert(0, str(ROOT / "backend"))
    from app.connectors.google_dns import GoogleDNSConnector, RECORD_TYPES
    from app.db.session import SessionLocal
    from app.main import app
    from app.services import domain_collection
    from app.services.investigations import confirm_scope, create_draft

    responses = json.loads(Path(__file__).with_name("dns-answers.json").read_text(encoding="utf-8"))

    scenarios = ("dns-demo.test", "dns-demo-alias.test", "dns-demo-empty.test", "dns-demo-failure.test")
    with SessionLocal.begin() as db:
        for domain in scenarios:
            case = create_draft(db, domain)
            confirm_scope(db, case, {
                "include_subdomains": False, "operator_label": "Synthetic DNS demo",
                "authorization_reference": "Fictional offline DNS fixture. No live queries.",
            })
            print(f"http://127.0.0.1:{port}/workspace/?investigation={case}  {domain}", flush=True)

    def respond(request):
        domain = request.url.params.get("name")
        record_type = request.url.params["type"]
        if domain == "dns-demo.test":
            return httpx.Response(200, json=responses[record_type])
        if domain == "dns-demo-failure.test":
            return httpx.Response(502)
        if domain not in scenarios:
            return httpx.Response(404)
        question = {"name": domain + ".", "type": RECORD_TYPES[record_type]}
        response = {"Status": 0, "Question": [question]}
        if domain == "dns-demo-alias.test" and record_type == "CNAME":
            response["Answer"] = [{**question, "TTL": 300, "data": "alias-target.example.test."}]
        return httpx.Response(200, json=response)

    class SyntheticDNS(GoogleDNSConnector):
        source_label = "Synthetic DNS fixture"
        privacy_url = ""

        def __init__(self):
            super().__init__(httpx.MockTransport(respond))

        @classmethod
        def supports_domain(cls, domain):
            return domain in scenarios

    configured = domain_collection.configured_connector
    domain_collection.configured_connector = lambda provider="dns": (
        SyntheticDNS if provider == "dns" else configured(provider)
    )
    uvicorn.run(app, host="127.0.0.1", port=port, proxy_headers=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8002)
    args = parser.parse_args()
    os.chdir(ROOT)
    with TemporaryDirectory(prefix="bayyinah-dns-demo-") as temp:
        os.environ.update(DATABASE_URL="sqlite:///" + (Path(temp) / "demo.db").as_posix(),
                          ENVIRONMENT="development", DOMAIN_COLLECTION_ENABLED="true",
                          RDAP_COLLECTION_ENABLED="false", NVD_ADVISORY_COLLECTION_ENABLED="false")
        subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
        serve(args.port)
