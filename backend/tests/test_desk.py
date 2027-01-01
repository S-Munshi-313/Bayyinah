import base64
import hashlib
import pytest
from fastapi.testclient import TestClient
from app.core.config import settings
from app.main import app
from app.db.session import get_db
from app.api.v1.desk import Board
from app.services.archive_demo import archive_story

ROOT = "/api/v1/cases"


@pytest.fixture()
def local(db, monkeypatch):
    monkeypatch.setattr(settings, "environment", "local")
    from sqlalchemy.orm import Session

    def session():
        with Session(db.get_bind()) as isolated:
            yield isolated

    monkeypatch.setitem(app.dependency_overrides, get_db, session)
    # Match the launcher's SQLite ON DELETE behavior on the shared test connection.
    with db.get_bind().connect() as conn:
        previous = conn.exec_driver_sql("PRAGMA foreign_keys").scalar_one()
        conn.exec_driver_sql("PRAGMA foreign_keys=ON")
        try:
            with TestClient(app, base_url="http://127.0.0.1:8001", client=("127.0.0.1", 12345)) as client:
                yield client
        finally:
            if not previous:
                conn.exec_driver_sql("PRAGMA foreign_keys=OFF")


def open_case(client):
    r = client.post(ROOT, json={"title": "Coastal archives", "objective": "Compare records"})
    assert r.status_code == 201, r.text
    return ROOT + "/" + r.json()["id"]


def payload(data):
    from app.api.v1.desk import Card

    fields = {k: data[k] for k in Board.model_fields}
    fields["cards"] = [{k: c[k] for k in Card.model_fields} for c in data["cards"]]
    return Board.model_validate(fields).model_dump(mode="json")


def test_demo(local):
    key = local.post(ROOT + "/demo", json={}).json()["id"]
    assert local.post(ROOT + "/demo", json={}).json()["id"] == key
    path = ROOT + "/" + key
    data = local.get(path).json()
    assert data["demo"] and data["title"] == "Sakura \u2014 Demonstration Investigation"
    assert data["id"] == "sakura-demonstration"
    assert len(data["cards"]) >= 20 and len(data["links"]) >= 20
    assert all(c["notes"] for c in data["cards"])
    assert any(c["published"] == "2022-02-15" and "medium.com" in c["url"] for c in data["cards"])
    assert not any(c["status"] == "Unreviewed" for c in data["cards"])
    assert all(c["confidence"]["reason"] for c in data["cards"] if c["finding"])
    assert local.delete(path + "/demo?revision=0").status_code == 409
    assert local.delete(path + "/demo?revision=1").status_code == 204
    assert local.get(path).status_code == 404
    assert local.delete(open_case(local) + "/demo?revision=0").status_code == 409


def test_layout_lineage_and_optimistic_save(local):
    path = open_case(local)
    board = archive_story()
    r = local.post(path, json=board)
    assert r.status_code == 200, r.text
    assert local.post(path, json=board).status_code == 409
    saved = local.get(path).json()
    first = saved["cards"][0]
    for card in saved["cards"]:
        for k in ("original", "created", "updated", "digest"):
            card.pop(k)
    board = payload(saved)
    board["camera"] = {"x": 4, "y": 29, "zoom": 0.42}
    board["cards"][0].update(text="Annotation", x=-102, width=333)
    board["links"][0]["label"] = "Revised link"
    assert local.post(path, json=board).status_code == 200
    reloaded = local.get(path).json()
    item = next(c for c in reloaded["cards"] if c["id"] == first["id"])
    assert item["x"] == -102 and item["width"] == 333
    assert item["text"] == "Annotation" and item["original"]["text"] != "Annotation"
    assert reloaded["camera"] == board["camera"] and reloaded["links"] == board["links"]
    assert local.get(path + "/history").json()[0]["revision"] == 2
    board["revision"] = 2
    board["links"][0]["target"] = "foreign"
    assert local.post(path, json=board).status_code == 422
    board["links"] = []
    board["cards"][0].update(status="Verified", reason="")
    assert local.post(path, json=board).status_code == 422
    assert local.get(path).json()["revision"] == 2


def test_archive_restore(local):
    path = open_case(local)
    body = {"revision": 0, "title": "Edited", "archived": True}
    assert local.post(path + "/manage", json=body).is_success
    assert local.post(path, json=dict(archive_story(), revision=1)).status_code == 409
    assert local.post(path + "/manage", json={**body, "revision": 1, "archived": False}).is_success
    assert local.get(path).json()["title"] == "Edited"


def test_local_boundaries(local):
    for headers in ({"origin": "null"}, {"origin": "https://foreign.test"}, {"host": "evil.test"},
                    {"sec-fetch-site": "cross-site"}, {"x-forwarded-for": "127.0.0.1"}):
        assert local.get(ROOT, headers=headers).status_code == 403
        assert local.post(ROOT, headers=headers, json={"title": "Wrong"}).status_code == 403
    assert local.post(ROOT, headers={"origin": "http://127.0.0.1:8001", "sec-fetch-site": "same-origin"},
                      json={"title": "Local"}).status_code == 201


def test_attachment_scope_digest_and_validation(local):
    path = open_case(local)
    other = open_case(local)
    raw = b"%PDF-1.4\n%fictional\n%%EOF"
    body = dict(name="Archive.pdf", data=base64.b64encode(raw).decode())
    for name in ("../Archive.pdf", "C:\\work.pdf", "evil.html", "fake.jpg"):
        assert local.post(path + "/files", json={**body, "name": name}).status_code in (415, 422)
    data = local.post(path + "/files", json=body).json()
    assert data["digest"] == hashlib.sha256(raw).hexdigest()
    assert local.post(path + "/files", json=body).json()["duplicate"]
    assert local.get(path + "/files/" + data["digest"]).content == raw
    assert local.get(other + "/files/" + data["digest"]).status_code == 404
    board = archive_story()
    board["cards"][0]["file"] = data["digest"]
    assert local.post(other, json=board).status_code == 422
    assert local.get(other).json()["cards"] == []
    assert local.post(path, json=board).is_success


def test_large_connected_case(local):
    path = open_case(local)
    cards = [dict(id=str(i), title=f"Record {i}", kind="note", x=i % 10 * 350, y=i // 10 * 220)
             for i in range(100)]
    links = [dict(id=f"e{i}", source=str(i % 100), target=str((i + 1 + i // 100) % 100),
                  label="Mentions") for i in range(150)]
    assert local.post(path, json=dict(title="Large", revision=0, cards=cards, links=links)).is_success
    board = local.get(path).json()
    assert (len(board["cards"]), len(board["links"])) == (100, 150)




def test_copy_preserves_sources_but_is_independent(local):
    path = open_case(local)
    body = archive_story()
    assert local.post(path, json=body).is_success
    assert local.post(path + "/duplicate?revision=0", json={}).status_code == 409
    result = local.post(path + "/duplicate?revision=1", json={})
    assert result.status_code == 201, result.text
    clone = ROOT + "/" + result.json()["id"]
    one, two = local.get(path).json(), local.get(clone).json()
    assert one["cards"] == two["cards"] and one["links"] == two["links"]
    assert not two["domain_id"] and not two["demo"]
    assert local.post(clone, json=dict(payload(two), links=[], cards=[])).is_success
    assert len(local.get(path).json()["cards"]) == 12
    assert local.post(ROOT + "/" + local.post(ROOT + "/demo", json={}).json()["id"] +
                      "/duplicate?revision=1", json={}).status_code == 409


def test_domain_bridge(local):
    path = "/api/v1/investigations/"
    record = local.post(path, json=dict(domain="museum.test")).json()
    assert record["id"]
    address = ROOT + "/domain-" + str(record["id"])
    result = local.get(address)
    assert result.is_success, result.text
    board = result.json()
    assert board["domain_id"] == record["id"] and not board["sources"]
    assert local.post(address + "/duplicate?revision=0", json={}).status_code == 409
    item = archive_story()
    item["cards"][0]["evidence_id"] = 900
    assert local.post(address, json=item).status_code == 422
    assert local.get(address).json()["revision"] == 0


def test_invalid_graph_and_input_limits(local):
    path = open_case(local)
    board = archive_story()
    for patch in ({"revision":-1}, {"links":board["links"]*2}, {"cards":board["cards"]*2},
                  {"camera":{"zoom":0}}, {"title":"   "}, {"title":"x"*161}):
        assert local.post(path, json={**board,**patch}).status_code == 422
    assert local.get(path).json()["revision"] == 0
    assert local.post(path, json=board).is_success
    data = local.get(path).json()
    snapshot = payload(data)
    snapshot["cards"][0]["kind"] = "note"
    assert local.post(path, json=snapshot).status_code == 409
    assert local.get(path).json()["revision"] == 1
    assert local.post(path + "/files", json={"name":"blank.pdf","data":"***"}).status_code == 422
    assert local.post(path + "/files", json={"name":"bad.exe","data":"aGVsbG8="}).status_code == 415


def test_original_integrity_and_history(local):
    path = open_case(local)
    data = archive_story()
    assert local.post(path, json=data).is_success
    first = local.get(path).json()
    updated = payload(first)
    item = updated["cards"][0]
    item["notes"] = "Second source contradicts the first."
    assert local.post(path, json=updated).is_success
    assert local.get(path).json()["cards"][0]["digest"] == first["cards"][0]["digest"]
    assert local.get(path + "/history").json()[0]["changes"][item["id"]]["previous"]["notes"] == first["cards"][0]["notes"]




def test_large_layout_reload_and_delete_restore(local):
    path = open_case(local)
    data = archive_story()
    assert local.post(path, json=data).is_success
    one = local.get(path).json()
    original = payload(one)
    first = original["cards"][0]
    smaller = dict(original, cards=original["cards"][1:], links=[])
    assert local.post(path, json=smaller).is_success
    assert local.post(path, json={**original, "revision": 2}).is_success
    result = local.get(path).json()
    assert result["links"] == original["links"]
    assert result["cards"][0]["digest"] == one["cards"][0]["digest"]
    assert result["cards"][0]["title"] == first["title"]


def test_domain_payload_reference_integrity(local, db):
    from app.services.investigations import confirm_scope, ingest_fixture
    path = "/api/v1/investigations/"
    row = local.post(path, json={"domain":"example.test"}).json()
    key = ROOT + "/domain-" + str(row["id"])
    from sqlalchemy.orm import Session
    with Session(db.get_bind()) as isolated, isolated.begin():
        confirm_scope(isolated, row["id"], dict(operator_label="Fixture", authorization_reference="Offline",
                                                include_subdomains=True))
        ingest_fixture(isolated, row["id"], "dns-first", 262144)
    item = local.get(key)
    assert item.is_success, item.text
    source = item.json()["sources"][0]
    board = archive_story()
    board["cards"][0].update(evidence_id=source["id"])
    assert local.post(key, json=board).is_success
    card = next(c for c in local.get(key).json()["cards"] if c["evidence_id"])
    assert card["original"]["digest"] == source["payload_sha256"]
    assert card["original"]["result"]
    next_board = payload(local.get(key).json())
    ref = next(c for c in next_board["cards"] if c["evidence_id"])
    ref["assessment_id"] = 999
    assert local.post(key, json=next_board).status_code == 409
    assert local.post(open_case(local), json=board).status_code == 422


def test_permanent_delete_requires_current_archived_desk_record(local):
    path = open_case(local)
    other = open_case(local)
    assert local.post(path, json=archive_story()).status_code == 200

    def remove(revision, text="DELETE"):
        return local.delete(path, params={"revision": revision, "confirmation": text})

    def archive(value):
        data = local.get(path).json()
        body = {key: data[key] for key in ("title", "objective", "revision")}
        assert local.post(path + "/manage", json={**body, "archived": value}).is_success
        return local.get(path).json()["revision"]

    assert remove(1).status_code == 409
    old = archive(True)
    assert remove(old, "no").status_code == 422
    assert remove(archive(False)).status_code == 409
    current = archive(True)
    assert remove(old).status_code == 409
    assert remove(current).status_code == 204
    assert local.get(path).status_code == 404
    assert local.get(other).status_code == 200
    assert local.get(ROOT).is_success


def test_report_image_metadata(local):
    path = open_case(local)
    image = local.post(path + "/files", json={"name": "archive.png", "data": "iVBORw0KGgo="}).json()
    board = payload(local.get(path).json())
    card = dict(id="archive", title="Archive", kind="image", x=0, y=0, file=image["digest"])
    board["cards"] = [card]
    assert local.post(path, json=board).is_success
    initial = local.get(path).json()
    board = payload(initial)
    card = board["cards"][0]
    card["poc"] = dict(title="Detail", context="Fictional", order=1)
    assert local.post(path, json=board).is_success
    saved = local.get(path).json()
    assert saved["cards"][0]["poc"] == card["poc"]
    assert saved["cards"][0]["digest"] == initial["cards"][0]["digest"]
    board = payload(saved)
    board["cards"][0]["poc"]["order"] = 0
    assert local.post(path, json=board).status_code == 422
    assert local.post(open_case(local), json={**board, "revision": 0, "cards": [card]}).status_code == 422
    board["cards"][0]["poc"] = None
    assert local.post(path, json=board).is_success
    assert local.get(path).json()["cards"][0]["poc"] is None


def test_training_nested_records_and_report(local):
    path = ROOT + "/" + local.post(ROOT + "/training", json={}).json()["id"]
    original = local.get(path).json()
    assert original["demo"] and len(original["files"]) == 3
    assert original["report"]["reference"] == "SAKURA-01"
    for item in original["files"]:
        content = local.get(path + "/files/" + item["digest"]).content
        assert hashlib.sha256(content).hexdigest() == item["digest"]
    board = payload(original)
    by_id = {c["id"]: c for c in board["cards"]}
    assert by_id["tip-ref"]["parent"] == "tip"
    assert any(l["kind"] == "conflicts" for l in board["links"])
    by_id["tip"]["parent"] = "tip-ref"
    assert local.post(path, json=board).status_code == 422
    by_id["tip"]["parent"] = "missing"
    assert local.post(path, json=board).status_code == 422
    by_id["tip"]["parent"] = None
    for score, reason in ((0, " "), (-1, "review"), (101, "review"), (True, "review")):
        by_id["format"]["confidence"] = {"score": score, "reason": reason}
        assert local.post(path, json=board).status_code == 422
    by_id["format"]["confidence"] = {"score": 0, "reason": "Training check"}
    by_id["tip"]["viewport"] = dict(x=32, y=54, zoom=1.2)
    board["report"]["summary"] = "Investigator summary"
    assert local.post(path, json=board).is_success
    assert local.post(ROOT + "/training", json={}).is_success
    saved = local.get(path).json()
    assert saved["report"]["summary"] == "Investigator summary"
    assert saved["conclusion"] == original["conclusion"]
    cards = {c["id"]: c for c in saved["cards"]}
    assert cards["format"]["confidence"]["score"] == 0
    assert cards["tip"]["viewport"]["x"] == 32
    assert local.post(ROOT + "/demo", json={}).json()["id"] == "sakura-demonstration"


def test_annotations_are_not_evidence(local):
    path = ROOT + "/" + local.post(ROOT + "/training", json={}).json()["id"]
    board = payload(local.get(path).json())
    roots = {c["id"] for c in board["cards"] if not c["parent"]}
    assert len(roots) == 6
    seen = {"tip"}
    while True:
        before = len(seen)
        for edge in board["links"]:
            pair = {edge["source"], edge["target"]}
            if seen & pair:
                seen.update(pair)
        if len(seen) == before:
            break
    assert seen == {c["id"] for c in board["cards"]}
    for key in roots:
        assert sum(c["parent"] == key for c in board["cards"]) >= 2
    assert board["annotations"][0]["text"] == "Click a card to focus. Double-click to explore its submap."
    assert any(c["event"] == "2021-01-23" for c in board["cards"])
    before = local.get(ROOT).json()
    item = dict(id="caption", graph=True, x=35, y=-40, width=385, height=90, text="Lead",
                size=29, bold=True, color="#e1ca96", align="center")
    board["annotations"].append(item)
    for invalid in (dict(color="url(http://example.test)"), dict(parent="tip"), dict(size=0), dict(width=9)):
        item.update(invalid)
        assert local.post(path, json=board).status_code == 422
        item.update(color="#e1ca96", parent=None, size=29, width=385)
    assert local.post(path, json=board).is_success
    saved = local.get(path).json()
    caption = next(a for a in saved["annotations"] if a["id"] == "caption")
    assert caption["bold"] and caption["x"] == 35
    assert caption["color"] == "#e1ca96"
    assert len(saved["cards"]) == len(board["cards"])
    assert local.get(ROOT).json()[0]["count"] == before[0]["count"]
