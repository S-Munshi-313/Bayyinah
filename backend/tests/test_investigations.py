from base64 import b64decode
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.db.session import get_db
from app.db.sqlite import enable_sqlite_foreign_keys
from app.main import app
from app.models.investigations import entities, evidence, observations
from app.services import investigations as service


PREFIX = "/api/v1/investigations"
CONFIRMATION = {
    "include_subdomains": True,
    "operator_label": "Local tester",
    "authorization_reference": "Bundled synthetic data",
}


@pytest.fixture
def local_client(db, monkeypatch):
    sessions = sessionmaker(db.get_bind())

    def override_get_db():
        with sessions() as session:
            yield session

    monkeypatch.setitem(app.dependency_overrides, get_db, override_get_db)
    with TestClient(app, base_url="http://localhost", client=("127.0.0.1", 12345)) as local:
        yield local


def create(client, domain="Example.test."):
    response = client.post(PREFIX + "/", json={"domain": domain})
    assert response.status_code == 201, response.text
    return f"{PREFIX}/{response.json()['id']}"


def confirm(client, path, **changes):
    return client.post(path + "/scope-confirmation", json={**CONFIRMATION, **changes})


def ingest(client, path, key="dns-first"):
    return client.post(path + "/fixture-ingestions", json={"fixture_key": key})


def test_local_gate_and_fixture_opt_in(client, local_client, monkeypatch):
    monkeypatch.setattr(settings, "environment", "development")
    monkeypatch.setattr(settings, "fixture_ingestion_enabled", False)
    assert client.post(PREFIX + "/", json={"domain": "example.test"}).status_code == 403
    assert local_client.post(PREFIX + "/", headers={"Host": "external.test"},
                             json={"domain": "example.test"}).status_code == 403
    path = create(local_client)
    assert ingest(local_client, path).status_code == 404
    monkeypatch.setattr(settings, "environment", "production")
    assert local_client.get(path).status_code == 404


def test_scope_and_limits(local_client, monkeypatch):
    monkeypatch.setattr(settings, "fixture_ingestion_enabled", True)
    assert local_client.post(PREFIX + "/", json={"domain": "https://example.test"}).status_code == 422
    path = create(local_client)
    assert local_client.get(path).json()["root_domain"] == "example.test"
    assert ingest(local_client, path).status_code == 409
    first = confirm(local_client, path)
    assert first.json()["authorization_status"] == "self_attested"
    assert confirm(local_client, path).json() == first.json()
    assert confirm(local_client, path, include_subdomains=False).status_code == 409
    unrelated = create(local_client, "otherexample.test")
    assert confirm(local_client, unrelated).status_code == 200
    assert ingest(local_client, unrelated).status_code == 422
    exact_only = create(local_client)
    assert confirm(local_client, exact_only, include_subdomains=False).status_code == 200
    assert ingest(local_client, exact_only).status_code == 422
    assert local_client.get(path).json()["status"] == "ready"
    monkeypatch.setattr(settings, "evidence_max_bytes", 1)
    assert ingest(local_client, path).status_code == 413


def test_history_replay_and_traceability(local_client, monkeypatch):
    monkeypatch.setattr(settings, "fixture_ingestion_enabled", True)
    path = create(local_client)
    assert confirm(local_client, path).status_code == 200
    # Ingest out of time order to verify findings use observation time.
    later = ingest(local_client, path, "dns-second")
    assert later.status_code == 200, later.text
    assert local_client.get(path + "/findings/").json()["total"] == 0
    earlier = ingest(local_client, path)
    assert earlier.status_code == 200, earlier.text
    assert ingest(local_client, path).json() == earlier.json()
    assert local_client.get(path + "/evidence/?limit=1").json()["total"] == 2
    history = local_client.get(path + "/observations/").json()
    assert history["total"] == 2
    assert [observation["evidence_id"] for observation in history["items"]] == [
        later.json()["evidence_id"], earlier.json()["evidence_id"],
    ]
    finding, = local_client.get(path + "/findings/").json()["items"]
    detail = local_client.get(f"{path}/findings/{finding['id']}").json()
    assert detail["verification_status"] == "rule_verified"
    assert [item["object"] for item in detail["support"]] == ["192.0.2.10", "192.0.2.20"]

    first_evidence_id = earlier.json()["evidence_id"]
    saved = local_client.get(f"{path}/evidence/{first_evidence_id}").json()
    assert b64decode(saved["payload_base64"]) == service.FIXTURES["dns-first"]
    assert saved["payload_sha256"] == sha256(service.FIXTURES["dns-first"]).hexdigest()
    other = create(local_client)
    assert local_client.get(f"{other}/evidence/{first_evidence_id}").status_code == 404
    assert local_client.get(f"{other}/findings/{finding['id']}").status_code == 404

    changed = service.FIXTURES["dns-first"].replace(b"192.0.2.10", b"192.0.2.30")
    monkeypatch.setitem(service.FIXTURES, "dns-first", changed)
    assert ingest(local_client, path).status_code == 409


def test_partial_failure_rolls_back(local_client, db, monkeypatch):
    monkeypatch.setattr(settings, "fixture_ingestion_enabled", True)
    path = create(local_client)
    assert confirm(local_client, path).status_code == 200

    def fail(*args):
        raise RuntimeError("Synthetic derivation failure")

    monkeypatch.setattr(service, "record_address_findings", fail)
    with pytest.raises(RuntimeError, match="Synthetic derivation failure"):
        ingest(local_client, path)
    for table in (evidence, entities, observations):
        assert db.scalar(sa.select(sa.func.count()).select_from(table)) == 0


def test_concurrent_retry_uses_existing_result(tmp_path):
    from app.db.base import Base
    from app.models.investigations import investigations

    engine = sa.create_engine(sa.URL.create("sqlite", database=str(tmp_path / "retry.db")))
    enable_sqlite_foreign_keys(engine)
    Base.metadata.create_all(engine)
    sessions = sessionmaker(engine)
    try:
        with sessions.begin() as db:
            investigation_id = service.insert_row(
                db, investigations, root_domain="example.test", status="draft", created_at=service.utc_now(),
            )
            service.confirm_scope(db, investigation_id, CONFIRMATION)

        def ingest_once(_):
            with sessions.begin() as db:
                return service.ingest_fixture(db, investigation_id, "dns-first", 1024)

        with ThreadPoolExecutor(max_workers=2) as workers:
            first, second = workers.map(ingest_once, range(2))
        assert first == second
        with sessions() as db:
            assert db.scalar(sa.select(sa.func.count()).select_from(evidence)) == 1
    finally:
        engine.dispose()


def test_migration_preserves_legacy_rows_and_enforces_scope(tmp_path, monkeypatch):
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    config = Config(str(root / "alembic.ini"))
    config.set_main_option("script_location", (root / "backend/migrations").as_posix())
    url = sa.URL.create("sqlite", database=str(tmp_path / "migration.db"))
    monkeypatch.setattr(settings, "database_url", url.render_as_string(hide_password=False))
    engine = sa.create_engine(url)
    enable_sqlite_foreign_keys(engine)
    try:
        command.upgrade(config, "head")
        command.check(config)
        command.downgrade(config, "base")
        command.upgrade(config, "429668071534")
        with engine.begin() as connection:
            connection.execute(sa.text(
                "INSERT INTO connectors (id, name, enabled, created_at) VALUES (1, 'legacy', 1, '2026-01-01')"
            ))
        command.upgrade(config, "d2a10f130013")
        with engine.begin() as connection:
            connection.execute(sa.text(
                "INSERT INTO investigations (id, root_domain, status, created_at) "
                "VALUES (41, 'existing.test', 'draft', '2026-01-01')"
            ))
        command.upgrade(config, "head")
        with engine.connect() as connection:
            existing = connection.execute(sa.text(
                "SELECT root_domain, archived_at FROM investigations WHERE id = 41"
            )).one()
            assert existing == ("existing.test", None)
        assert "findings" in sa.inspect(engine).get_table_names()
        command.check(config)
        with engine.begin() as connection:
            assert connection.scalar(sa.text("PRAGMA foreign_keys")) == 1
            assert connection.scalar(sa.text("SELECT name FROM connectors WHERE id = 1")) == "legacy"
            connection.execute(sa.text(
                "INSERT INTO investigations (id, root_domain, status, created_at) VALUES "
                "(1, 'example.test', 'ready', '2026-01-01'), (2, 'example.test', 'ready', '2026-01-01')"
            ))
            connection.execute(sa.text(
                "INSERT INTO investigation_scopes "
                "(id, investigation_id, include_subdomains, confirmed_at, operator_label, authorization_reference) "
                "VALUES (1, 1, 1, '2026-01-01', 'tester', 'fixture')"
            ))
            with pytest.raises(IntegrityError):
                connection.execute(sa.insert(evidence).values(
                    investigation_id=2, scope_id=1, source_kind="synthetic_fixture",
                    source_label="fixture", source_event_key="event", media_type="application/json",
                    payload_bytes=b"{}", payload_sha256="0" * 64,
                    ingested_at=service.utc_now(), source_event_at=service.utc_now(),
                ))
        command.downgrade(config, "429668071534")
        assert "findings" not in sa.inspect(engine).get_table_names()
        with engine.connect() as connection:
            assert connection.scalar(sa.text("SELECT name FROM connectors WHERE id = 1")) == "legacy"
    finally:
        engine.dispose()

@pytest.fixture
def nvd_source(db):
    from app.models.entities import Connector, Source

    connector = Connector(name="nvd", enabled=True)
    source = Source(name="NVD", source_type="vulnerability", connector=connector)
    db.add(source)
    db.commit()
    source_id = source.id
    db.rollback()
    return source_id


@pytest.fixture
def nvd_response(monkeypatch):
    import json

    import httpx

    from app.api.v1.investigations import get_nvd_connector
    from app.connectors.nvd import NVDConnector

    state = {
        "entries": [{"cve": {
            "id": "CVE-2099-1234",
            "vulnStatus": "Analyzed",
            "published": "2026-01-01T00:00:00.000",
            "lastModified": "2026-01-02T00:00:00.000",
        }}],
        "status": 200,
        "calls": 0,
    }

    def handle(request):
        assert request.url.host == "services.nvd.nist.gov"
        assert dict(request.url.params) == {"cveIds": "CVE-2099-1234"}
        state["calls"] += 1
        state["payload"] = json.dumps({"vulnerabilities": state["entries"]}).encode()
        return httpx.Response(state["status"], content=state["payload"],
                              headers={"Content-Type": "application/json"})

    monkeypatch.setitem(app.dependency_overrides, get_nvd_connector,
                        lambda: NVDConnector(transport=httpx.MockTransport(handle)))
    monkeypatch.setattr(settings, "nvd_advisory_collection_enabled", True)
    return state


def post_advisory(client, path, source_id, request_id, cve_id="CVE-2099-1234"):
    return client.post(path + "/nvd-advisories", json={
        "source_id": source_id, "request_id": request_id, "cve_id": cve_id,
    })


def test_nvd_advisory_traceability_and_history(local_client, nvd_source, nvd_response, monkeypatch):
    from datetime import timedelta
    from uuid import uuid4

    from app.services import advisories

    path = create(local_client)
    request_id = str(uuid4())
    assert post_advisory(local_client, path, nvd_source, request_id).status_code == 409
    assert nvd_response["calls"] == 0
    assert confirm(local_client, path).status_code == 200
    first = post_advisory(local_client, path, nvd_source, request_id)
    assert first.status_code == 200, first.text
    advisory = first.json()
    assert advisory["publication_status"] == "Analyzed"
    assert advisory["source_id"] == nvd_source
    assert advisory["modified_at"] == "2026-01-02T00:00:00+00:00"
    evidence_id = advisory["evidence_id"]
    saved = local_client.get(f"{path}/evidence/{evidence_id}").json()
    assert b64decode(saved["payload_base64"]) == nvd_response["payload"]
    assert saved["payload_sha256"] == sha256(nvd_response["payload"]).hexdigest()
    assert saved["scope_id"] > 0
    run = local_client.get("/api/v1/collections/").json()["runs"][0]
    assert run["run_id"] == advisory["collection_run_id"]
    assert run["status"] == "completed"

    assert post_advisory(local_client, path, nvd_source, request_id).json() == advisory
    assert post_advisory(local_client, path, nvd_source, request_id, "CVE-2099-1235").status_code == 409
    assert post_advisory(local_client, path, nvd_source, str(uuid4())).status_code == 429
    assert nvd_response["calls"] == 1

    now = advisories.utc_now()
    monkeypatch.setattr(advisories, "utc_now", lambda: now + timedelta(seconds=7))
    nvd_response["entries"][0]["cve"]["lastModified"] = "2026-01-03T00:00:00.000"
    second = post_advisory(local_client, path, nvd_source, str(uuid4()))
    assert second.status_code == 200, second.text
    history = local_client.get(path + "/nvd-advisories").json()
    assert [row["evidence_id"] for row in history["items"]] == [second.json()["evidence_id"], evidence_id]
    assert local_client.get(f"{path}/evidence/{evidence_id}").json() == saved
    assert local_client.get(path + "/findings/").json()["total"] == 0
    other = create(local_client)
    assert local_client.get(other + "/nvd-advisories").json()["total"] == 0


@pytest.mark.parametrize("failure, expected", [
    ("mismatch", 502), ("missing", 404), ("rate_limit", 429), ("oversize", 502),
])
def test_nvd_advisory_provider_failures(
    local_client, nvd_source, nvd_response, monkeypatch, failure, expected,
):
    from uuid import uuid4

    path = create(local_client)
    assert confirm(local_client, path).status_code == 200
    if failure == "mismatch":
        nvd_response["entries"][0]["cve"]["id"] = "CVE-2099-9999"
    elif failure == "missing":
        nvd_response["entries"] = []
    elif failure == "rate_limit":
        nvd_response["status"] = 429
    else:
        monkeypatch.setattr(settings, "evidence_max_bytes", 1)

    response = post_advisory(local_client, path, nvd_source, str(uuid4()))
    assert response.status_code == expected, response.text
    assert local_client.get(path + "/nvd-advisories").json()["total"] == 0
    assert local_client.get(path + "/evidence/").json()["total"] == 0
    assert local_client.get("/api/v1/collections/").json()["runs"][0]["status"] == "failed"


def test_nvd_advisory_disabled_by_default(local_client, nvd_source, nvd_response, monkeypatch):
    from uuid import uuid4

    monkeypatch.setattr(settings, "nvd_advisory_collection_enabled", False)
    path = create(local_client)
    assert confirm(local_client, path).status_code == 200
    assert post_advisory(local_client, path, nvd_source, str(uuid4())).status_code == 404
    assert nvd_response["calls"] == 0

def post_inventory(client, path, request_id, payload, media_type="application/json"):
    return client.post(
        path + "/software-inventory", content=payload,
        headers={"Content-Type": media_type, "Idempotency-Key": request_id},
    )


def inventory_payload(asset="APP.example.test.", version="02.4+build-7"):
    import json

    return json.dumps({
        "observed_at": "2026-02-01T07:00:00+01:00",
        "software": [
            {"asset": asset, "vendor": "Example", "product": "Example App", "version": version},
            {"asset": asset, "product": "Unknown version"},
        ],
    }, indent=2).encode()


def test_inventory_preserves_evidence_and_history(local_client):
    from uuid import uuid4

    path = create(local_client)
    request_id = str(uuid4())
    payload = inventory_payload()
    assert post_inventory(local_client, path, request_id, payload).status_code == 409
    assert confirm(local_client, path).status_code == 200

    response = post_inventory(local_client, path, request_id, payload)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["observation_count"] == 2
    assert post_inventory(local_client, path, request_id, payload).json() == result
    evidence_id = result["evidence_id"]
    saved = local_client.get(f"{path}/evidence/{evidence_id}").json()
    assert b64decode(saved["payload_base64"]) == payload
    assert saved["payload_sha256"] == sha256(payload).hexdigest()
    assert saved["source_kind"] == "operator_software_inventory"

    observations_response = local_client.get(path + "/software-inventory")
    unknown, known = observations_response.json()["items"]
    assert unknown["version"] is None
    assert known["version"] == "02.4+build-7"
    assert known["evidence_locator"] == "/software/0"
    assert known["evidence_id"] == evidence_id
    assert known["asset"] == "app.example.test"
    assert known["observed_at"] == "2026-02-01T06:00:00+00:00"
    assert known["asset_entity_id"] == unknown["asset_entity_id"]
    assert post_inventory(local_client, path, request_id, b" " + payload).status_code == 409

    update = post_inventory(local_client, path, str(uuid4()), inventory_payload(version="2.5"))
    assert update.status_code == 200
    page = local_client.get(path + "/software-inventory?limit=2").json()
    assert page["total"] == 4
    assert page["items"][1]["version"] == "2.5"
    page = local_client.get(path + "/software-inventory?skip=2&limit=2").json()
    assert page["items"][1]["version"] == "02.4+build-7"
    assert local_client.get(path + "/findings/").json()["total"] == 0

    other = create(local_client)
    assert local_client.get(other + "/software-inventory").json()["total"] == 0
    assert local_client.get(f"{other}/evidence/{evidence_id}").status_code == 404


def test_inventory_rejects_out_of_scope_and_invalid_documents(local_client, monkeypatch):
    from uuid import uuid4

    path = create(local_client)
    assert confirm(local_client, path, include_subdomains=False).status_code == 200
    request_id = str(uuid4())
    payload = inventory_payload("example.test")

    assert post_inventory(local_client, path, request_id, inventory_payload()).status_code == 422
    mixed_scope = payload.replace(b'"asset": "example.test"', b'"asset": "otherexample.test"', 1)
    assert post_inventory(local_client, path, request_id, mixed_scope).status_code == 422
    no_offset = payload.replace(b"+01:00", b"")
    assert post_inventory(local_client, path, request_id, no_offset).status_code == 422
    repeated_key = payload.replace(b'"product": "Example App"', b'"product": "one", "product": "two"')
    assert post_inventory(local_client, path, request_id, repeated_key).status_code == 422
    assert post_inventory(local_client, path, request_id, payload, "text/plain").status_code == 415

    monkeypatch.setattr(settings, "evidence_max_bytes", len(payload) - 1)
    assert post_inventory(local_client, path, request_id, payload).status_code == 413
    assert local_client.get(path + "/evidence/").json()["total"] == 0
    assert local_client.get(path + "/software-inventory").json()["total"] == 0

    monkeypatch.setattr(settings, "evidence_max_bytes", len(payload))
    assert post_inventory(local_client, path, request_id, payload).status_code == 200

def test_report_handles_draft_and_missing_investigations(local_client):
    path = create(local_client)
    response = local_client.get(path + "/report")
    assert response.status_code == 200, response.text
    report = response.json()
    assert report["investigation"]["scope"] is None
    assert report["coverage"] == {
        "scope_confirmed": False,
        "has_evidence": False,
        "sections_truncated": False,
        "unsupported_findings_included": 0,
    }
    assert all(section["total"] == 0 and section["items"] == [] for section in report["sections"].values())
    assert local_client.get(PREFIX + "/9999/report").status_code == 404
    assert local_client.get(path + "/report?section_limit=0").status_code == 422


def test_report_links_saved_evidence_and_explains_truncation(
    local_client, db, nvd_source, nvd_response, monkeypatch,
):
    from uuid import uuid4

    from app.models.investigations import finding_relationships

    monkeypatch.setattr(settings, "fixture_ingestion_enabled", True)
    path = create(local_client)
    assert confirm(local_client, path).status_code == 200
    assert ingest(local_client, path).status_code == 200
    assert ingest(local_client, path, "dns-second").status_code == 200
    assert post_inventory(local_client, path, str(uuid4()), inventory_payload()).status_code == 200
    assert post_advisory(local_client, path, nvd_source, str(uuid4())).status_code == 200

    response = local_client.get(path + "/report?section_limit=1&download=true")
    assert response.status_code == 200, response.text
    assert response.headers["Content-Disposition"].startswith("attachment;")
    assert response.headers["Cache-Control"] == "no-store"
    report = response.json()
    assert report["schema_version"] == 1
    assert report["investigation"]["scope"]["authorization_status"] == "self_attested"
    assert "authorization_reference" not in report["investigation"]["scope"]
    assert report["coverage"]["sections_truncated"] is True
    sections = report["sections"]
    observation, = sections["observations"]["items"]
    assert observation["subject"] == "app.example.test"
    assert observation["object"] == "192.0.2.20"
    assert sections["evidence"]["total"] == 4
    assert sections["evidence"]["truncated"] is True
    assert "payload_base64" not in sections["evidence"]["items"][0]
    assert local_client.get(sections["evidence"]["href"]).status_code == 200

    finding, = sections["findings"]["items"]
    assert finding["verification_status"] == "rule_verified"
    assert local_client.get(finding["href"]).status_code == 200
    assert len(finding["support"]) == 2
    for assertion in finding["support"]:
        referenced = local_client.get(assertion["evidence_href"]).json()
        assert referenced["id"] == assertion["evidence_id"]

    for name in ("software_inventory", "advisories", "observations"):
        item, = sections[name]["items"]
        assert local_client.get(item["evidence_href"]).json()["id"] == item["evidence_id"]

    other = create(local_client)
    assert local_client.get(other + "/report").json()["sections"]["evidence"]["total"] == 0
    db.execute(sa.delete(finding_relationships).where(finding_relationships.c.finding_id == finding["id"]))
    db.commit()
    report = local_client.get(path + "/report").json()
    assert report["coverage"]["unsupported_findings_included"] == 1
    assert report["sections"]["findings"]["items"][0]["support"] == []

def test_workspace_lists_investigations_without_scope_notes(local_client):
    first = create(local_client)
    assert confirm(local_client, first).status_code == 200
    create(local_client, "sample.test")
    response = local_client.get(PREFIX + "/?limit=1")
    assert response.status_code == 200
    page = response.json()
    assert page["total"] == 2
    assert page["items"][0]["root_domain"] == "sample.test"
    second_page = local_client.get(PREFIX + "/?skip=1&limit=1").json()
    assert second_page["items"][0]["status"] == "ready"
    assert "authorization_reference" not in second_page["items"][0]


def test_workspace_shell_is_local_and_uses_configured_api_prefix(
    client, local_client, tmp_path, monkeypatch,
):
    import app.main as application

    monkeypatch.setattr(application, "workspace_dist", tmp_path)
    assert local_client.get("/workspace/").status_code == 404
    (tmp_path / "index.html").write_text(
        '<meta name="bayyinah-api-root" content="__BAYYINAH_API_PREFIX__">',
        encoding="utf-8",
    )
    monkeypatch.setattr(settings, "api_v1_prefix", "/custom")
    response = local_client.get("/workspace/")
    assert response.status_code == 200
    assert 'content="/custom"' in response.text
    assert response.headers["cache-control"] == "no-store"
    assert client.get("/workspace/").status_code == 403

def test_workspace_explains_missing_investigation_tables(local_client, monkeypatch):
    from sqlalchemy.pool import StaticPool

    old_engine = sa.create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False},
    )
    sessions = sessionmaker(old_engine)

    def old_database():
        with sessions() as session:
            yield session

    monkeypatch.setitem(app.dependency_overrides, get_db, old_database)
    try:
        response = local_client.get(PREFIX + "/")
        assert response.status_code == 503
        assert response.json() == {"detail": {"code": "database_upgrade_required"}}
    finally:
        old_engine.dispose()


def test_demo_seed_is_labelled_offline_and_repeatable(local_client, db):
    from seed_demo import seed_demo

    assert local_client.get(PREFIX + "/").json()["items"] == []
    investigation_id = seed_demo(db, 256 * 1024)
    assert seed_demo(db, 256 * 1024) == investigation_id

    page = local_client.get(PREFIX + "/").json()
    assert page["total"] == 1
    assert page["items"][0]["is_synthetic_demo"] is True
    path = f"{PREFIX}/{investigation_id}"
    report = local_client.get(path + "/report?download=true").json()
    assert report["investigation"]["is_synthetic_demo"] is True
    sections = report["sections"]
    assert sections["evidence"]["total"] == 3
    assert sections["software_inventory"]["total"] == 1
    finding, = sections["findings"]["items"]
    assert len(finding["support"]) == 2
    for support in finding["support"]:
        assert local_client.get(support["evidence_href"]).status_code == 200

    regular = create(local_client, "bayyinah-demo.test")
    assert local_client.get(regular).json()["is_synthetic_demo"] is False

def test_workspace_favicon_serves_all_tab_sizes(client):
    from struct import unpack_from

    response = client.get("/favicon.ico")
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/x-icon"
    assert client.get("/workspace/favicon.ico").content == response.content
    content = response.content
    assert unpack_from("<HHH", content) == (0, 1, 3)
    for index, size in enumerate((16, 32, 48)):
        width, height, _, _, _, bits, length, offset = unpack_from("<BBBBHHII", content, 6 + index * 16)
        assert (width, height, bits) == (size, size, 32)
        assert content[offset:offset + 8] == b"\x89PNG\r\n\x1a\n"
        assert unpack_from(">IIBB", content, offset + 16) == (size, size, 8, 6)
        assert offset + length <= len(content)

def test_browser_can_create_and_confirm_a_local_draft(local_client):
    headers = {"Origin": "http://localhost", "Sec-Fetch-Site": "same-origin"}
    assert local_client.post(PREFIX + "/", headers=headers, json={"domain": "https://example.test"}).status_code == 422
    draft = local_client.post(PREFIX + "/", headers=headers, json={"domain": "Example.TEST."})
    assert draft.status_code == 201
    record = draft.json()
    path = f"{PREFIX}/{record['id']}"
    assert record["root_domain"] == "example.test"
    assert local_client.get(path).json()["scope"] is None

    confirmation = local_client.post(path + "/scope-confirmation", headers=headers, json=CONFIRMATION)
    assert confirmation.status_code == 200
    saved = local_client.get(path + "/report").json()
    assert saved["investigation"]["scope"]["authorization_status"] == "self_attested"
    assert saved["coverage"]["has_evidence"] is False
    assert local_client.post(path + "/scope-confirmation", headers=headers, json={
        **CONFIRMATION, "include_subdomains": False,
    }).status_code == 409
    assert local_client.post(path + "/fixture-ingestions", headers=headers, json={"fixture_key": "dns-first"}).status_code == 403


@pytest.mark.parametrize("headers", [
    {"Origin": "https://external.test"},
    {"Origin": "http://127.0.0.1"},
    {"Origin": "http://localhost:8001"},
    {"Origin": "null"},
    {"Sec-Fetch-Site": "cross-site"},
    {"Origin": "http://localhost", "Sec-Fetch-Site": "same-site"},
    {"Origin": "http://localhost", "Forwarded": "for=192.0.2.1"},
    {"Origin": "http://localhost", "X-Forwarded-Port": "8000"},
])
def test_browser_setup_rejects_other_origins_and_forwarding(local_client, headers):
    assert local_client.post(PREFIX + "/", headers=headers, json={"domain": "example.test"}).status_code == 403
    path = create(local_client)
    assert local_client.post(path + "/scope-confirmation", headers=headers, json=CONFIRMATION).status_code == 403
    assert local_client.get(path).json()["scope"] is None


def test_browser_setup_rejects_non_json(local_client):
    response = local_client.post(
        PREFIX + "/", content='{"domain":"example.test"}',
        headers={"Origin": "http://localhost", "Content-Type": "text/plain"},
    )
    assert response.status_code == 415
    assert local_client.get(PREFIX + "/").json()["total"] == 0

def test_local_browser_deletes_only_unconfirmed_drafts(local_client):
    headers = {"Origin": "http://localhost", "Sec-Fetch-Site": "same-origin"}
    draft = create(local_client, "mistyped.test")
    protected = create(local_client, "approved.test")
    assert confirm(local_client, protected, authorization_reference=" N/A ").json()["authorization_reference"] == "N/A"

    headers["If-Match"] = '"' + local_client.get(draft).json()["created_at"] + '"'
    assert local_client.delete(draft, headers={**headers, "If-Match": '"stale"'}).status_code == 412
    assert local_client.get(draft).status_code == 200
    assert local_client.delete(draft, headers=headers).status_code == 204
    assert local_client.get(draft).status_code == 404
    assert local_client.delete(draft, headers=headers).status_code == 404
    assert local_client.delete(protected, headers=headers).status_code == 409
    page = local_client.get(PREFIX + "/").json()
    assert [record["root_domain"] for record in page["items"]] == ["approved.test"]


@pytest.mark.parametrize("headers", [
    {"Origin": "https://external.test"},
    {"Origin": "http://localhost:8001"},
    {"Origin": "http://localhost", "X-Forwarded-For": "192.0.2.1"},
    {"Sec-Fetch-Site": "cross-site"},
])
def test_draft_delete_rejects_other_origins_and_forwarding(local_client, headers):
    draft = create(local_client)
    assert local_client.delete(draft, headers=headers).status_code == 403
    assert local_client.get(draft).status_code == 200


def test_draft_cleanup_preserves_scope_evidence_and_findings(local_client, db):
    from seed_demo import seed_demo

    path = f"{PREFIX}/{seed_demo(db, 256 * 1024)}"
    before = local_client.get(path + "/report").json()["sections"]
    assert local_client.delete(path, headers={"If-Match": '"unused"'}).status_code == 409
    after = local_client.get(path + "/report").json()["sections"]
    assert before == after

def test_archive_hides_confirmed_investigation_and_preserves_evidence(local_client, db):
    from seed_demo import seed_demo

    investigation_id = seed_demo(db, 256 * 1024)
    path = f"{PREFIX}/{investigation_id}"
    before = local_client.get(path + "/report").json()
    headers = {"Origin": "http://localhost", "Sec-Fetch-Site": "same-origin"}

    assert local_client.patch(path + "/archive", headers=headers, json={"archived": True}).status_code == 204
    assert local_client.get(PREFIX + "/").json()["total"] == 0
    archived, = local_client.get(PREFIX + "/?archived=true").json()["items"]
    assert archived["id"] == investigation_id and archived["archived_at"]
    assert local_client.patch(path + "/archive", headers=headers, json={"archived": True}).status_code == 204
    after = local_client.get(path + "/report").json()
    assert after["investigation"]["archived_at"] == archived["archived_at"]
    assert after["investigation"]["scope"] == before["investigation"]["scope"]
    assert after["sections"] == before["sections"]
    link = after["sections"]["findings"]["items"][0]["support"][0]["evidence_href"]
    assert local_client.get(link).status_code == 200
    assert local_client.delete(path, headers={**headers, "If-Match": '"unused"'}).status_code == 409

    assert local_client.patch(path + "/archive", headers=headers, json={"archived": False}).status_code == 204
    assert local_client.get(PREFIX + "/?archived=true").json()["total"] == 0
    assert local_client.get(PREFIX + "/").json()["items"][0]["archived_at"] is None


def test_archive_requires_confirmed_scope_and_local_origin(local_client):
    draft = create(local_client)
    url = draft + "/archive"
    assert local_client.patch(url, json={"archived": True}).status_code == 409
    assert confirm(local_client, draft).status_code == 200
    assert local_client.patch(url, json={"archived": True},
                              headers={"Origin": "http://external.test"}).status_code == 403
    assert local_client.patch(url, json={"archived": True},
                              headers={"Origin": "http://localhost", "Forwarded": "for=192.0.2.1"}).status_code == 403
    assert local_client.patch(url, json={"archived": "true"}).status_code == 422
    assert local_client.get(draft).json()["archived_at"] is None
    assert local_client.patch(url, json={"archived": True}).status_code == 204
    assert local_client.get(draft).json()["archived_at"] is not None

def test_inventory_deduplicates_bytes_and_normalized_rows(local_client):
    import json
    from uuid import uuid4

    path = create(local_client)
    assert confirm(local_client, path).status_code == 200
    payload = json.dumps({
        "observed_at": "2026-01-01T00:00:00Z",
        "software": [
            {"asset": "example.test", "product": "Example   App", "version": "V2+Build"},
            {"asset": "EXAMPLE.TEST", "product": "example app", "version": "V2+Build"},
            {"asset": "example.test", "product": "example app", "version": "v2+build"},
        ],
    }).encode()
    key, alias = str(uuid4()), str(uuid4())
    response = post_inventory(local_client, path, key, payload)
    assert response.status_code == 200
    first = response.json()
    assert first["observation_count"] == 2 and first["duplicate_entries"] == 1
    duplicate = post_inventory(local_client, path, alias, payload).json()
    assert duplicate == {**first, "duplicate": True}
    assert post_inventory(local_client, path, alias, b" " + payload).status_code == 409
    assert local_client.get(path + "/evidence/").json()["total"] == 1
    observations = local_client.get(path + "/software-inventory").json()["items"]
    assert {row["normalized_product"] for row in observations} == {"example app"}
    assert {row["normalized_version"] for row in observations} == {"V2+Build", "v2+build"}
    assert {row["evidence_locator"] for row in observations} == {"/software/0", "/software/2"}
    saved = local_client.get(f"{path}/evidence/{first['evidence_id']}").json()
    assert b64decode(saved["payload_base64"]) == payload
    assert saved["payload_sha256"] == first["payload_sha256"] == sha256(payload).hexdigest()
    assert observations[0]["imported_at"] == saved["ingested_at"]


def test_workspace_inventory_upload_uses_exact_local_origin(local_client):
    from uuid import uuid4

    path = create(local_client)
    assert confirm(local_client, path).status_code == 200
    headers = {"Origin": "http://localhost", "Content-Type": "application/json",
               "Idempotency-Key": str(uuid4())}
    assert local_client.post(path + "/software-inventory", content=inventory_payload(), headers={
        **headers, "Origin": "http://outside.test",
    }).status_code == 403
    assert local_client.post(path + "/software-inventory", content=inventory_payload(),
                             headers=headers).status_code == 200


def test_inventory_rolls_back_if_observation_write_fails(local_client, monkeypatch):
    from uuid import uuid4

    from app.services import inventory

    path = create(local_client)
    assert confirm(local_client, path).status_code == 200

    def fail(*args, **kwargs):
        raise RuntimeError("Synthetic persistence failure")

    monkeypatch.setattr(inventory, "get_or_create_entity", fail)
    with pytest.raises(RuntimeError, match="Synthetic persistence failure"):
        post_inventory(local_client, path, str(uuid4()), inventory_payload())
    assert local_client.get(path + "/evidence/").json()["total"] == 0
    assert local_client.get(path + "/software-inventory").json()["total"] == 0

def test_report_display_number_tracks_visible_investigations_without_reusing_ids(local_client):
    first = create(local_client, "first.test")
    second = create(local_client, "second.test")
    assert confirm(local_client, first).status_code == 200
    assert local_client.get(first + "/report").json()["investigation"]["display_number"] == 1
    assert local_client.get(second + "/report").json()["investigation"]["display_number"] == 2

    assert local_client.patch(first + "/archive", json={"archived": True}).status_code == 204
    active = local_client.get(second + "/report").json()["investigation"]
    assert active["display_number"] == 1
    assert active["id"] == int(second.rsplit("/", 1)[1])
    assert local_client.get(first + "/report").json()["investigation"]["display_number"] == 1

    assert local_client.post(first + "/permanent-deletion", json={"domain": "first.test"}).status_code == 204
    third = create(local_client, "third.test")
    assert local_client.get(first + "/report").status_code == 404
    assert local_client.get(third + "/report").json()["investigation"]["display_number"] == 2
