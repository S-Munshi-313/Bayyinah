import json
from datetime import datetime
from hashlib import sha256
from uuid import uuid4

import pytest
import sqlalchemy as sa

from app.models.advisory_sync import advisory_revisions, sync_pages
from app.models.entities import Source
from app.models.investigations import evidence
from app.models.inventory import saved_assessments, software_inventory
from app.services.applicability import evaluate
from app.services.inventory import import_inventory
from test_investigations import local_client, confirm, create

IDENTITY = ("a", "example", "product")


def criterion(version="1.2", identity=IDENTITY, vulnerable=True, suffix=":*:*:*:*:*:*:*", **extras):
    return {"criteria": "cpe:2.3:" + ":".join(identity) + ":" + version + suffix,
            "vulnerable": vulnerable, **extras}


def advisory(*criteria, operator="OR", **node_fields):
    return {"id": "CVE-2099-0001", "vulnStatus": "Analyzed", "configurations": [{"nodes": [
        {"operator": operator, "negate": False, "cpeMatch": list(criteria), **node_fields},
    ]}]}


@pytest.mark.parametrize(("record", "version", "expected"), [
    (advisory(criterion()), "1.2", "applicable"),
    (advisory(criterion("1.1"), criterion()), "1.2", "applicable"),
    (advisory(criterion()), "1.3", "not_applicable"),
    (advisory(criterion()), "01.2", "insufficient_evidence"),
    (advisory(criterion()), "1.2.0", "insufficient_evidence"),
    (advisory(criterion("buildA")), "builda", "insufficient_evidence"),
    (advisory(criterion()), None, "insufficient_evidence"),
    (advisory(criterion("*")), "1.2", "insufficient_evidence"),
    (advisory(criterion("1.2", versionEndExcluding="2.0")), "1.2", "insufficient_evidence"),
    (advisory(criterion(suffix=":sp1:*:*:*:*:*:*")), "1.2", "insufficient_evidence"),
    (advisory(criterion(identity=("a", "other", "product"))), "1.2", "insufficient_evidence"),
    (advisory(criterion(vulnerable=False)), "1.2", "insufficient_evidence"),
    (advisory(criterion(), negate=True), "1.2", "insufficient_evidence"),
    (advisory(criterion(), children=[{}]), "1.2", "insufficient_evidence"),
    (advisory(criterion(), criterion("1.2", ("o", "example", "os"), False), operator="AND"),
     "1.2", "potentially_applicable"),
    (advisory(criterion(), criterion("1.2", ("o", "example", "os"), False), operator="OR"),
     "1.2", "insufficient_evidence"),
    (advisory(criterion(), criterion("1.3"), operator="AND"), "1.2", "insufficient_evidence"),
    (dict(advisory(criterion()), vulnStatus="Rejected"), "1.2", "insufficient_evidence"),
    (dict(advisory(criterion()), configurations=[{}, {}]), "1.2", "insufficient_evidence"),
])
def test_rules(record, version, expected):
    assert evaluate(record, IDENTITY, version)[0] == expected


def test_assessment_links_verified_evidence_and_is_scoped(local_client, db):
    path = create(local_client)
    confirm(local_client, path)
    investigation_id = int(path.rsplit("/", 1)[1])
    raw_inventory = json.dumps({"observed_at": "2026-01-01T00:00:00Z", "software": [
        {"asset": "example.test", "vendor": "Example", "product": "Product", "version": "1.2"},
    ]}).encode()
    import_inventory(db, investigation_id, uuid4(), raw_inventory)
    source = Source(name="Synthetic NVD", source_type="public_api")
    db.add(source)
    db.flush()
    record = advisory(criterion())
    payload = json.dumps({"vulnerabilities": [{"cve": record}]}).encode()
    now = datetime(2026, 1, 1)
    page_id = db.execute(sync_pages.insert().values(
        source_id=source.id, sha256=sha256(payload).hexdigest(), payload=payload, retrieved_at=now,
        window_start=now, window_end=now, start_offset=0,
    )).inserted_primary_key[0]
    digest = sha256(json.dumps(record, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    revision_id = db.execute(advisory_revisions.insert().values(
        source_id=source.id, page_id=page_id, cve_id=record["id"], sha256=digest, entry_index=0,
        published_at=now, modified_at=now, status=record["vulnStatus"],
    )).inserted_primary_key[0]
    item = db.execute(sa.select(software_inventory)).mappings().one()
    db.commit()
    revision_list = local_client.get("/api/v1/advisory-sync/revisions", params={"cve_id": record["id"]})
    assert revision_list.json()[0]["id"] == revision_id
    body = {"inventory_id": item.id, "revision_id": revision_id, "part": "a",
            "vendor": "example", "product": "product", "identity_confirmed": True}
    url = path + "/software-applicability"
    response = local_client.post(url, json=body)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["status"] == "applicable"
    assert result["confidence"] == "Not assessed"
    assert result["inventory"] == {"evidence_id": item.evidence_id, "pointer": "/software/0"}
    assert result["advisory"] == {"page_id": page_id, "cve_id": record["id"], "pointer": "/vulnerabilities/0/cve"}
    assert local_client.post(url, json=body).json() == result
    assert local_client.post(url, json=dict(body, identity_confirmed=False)).status_code == 422
    assert local_client.post(url, json=body, headers={"Origin": "https://example.test"}).status_code == 403
    other = create(local_client, "other.test")
    assert local_client.post(other + "/software-applicability", json=body).status_code == 409
    confirm(local_client, other)
    assert local_client.post(other + "/software-applicability", json=body).status_code == 404
    saved_url = path + "/software-assessments"
    saved = local_client.post(saved_url, json=body)
    assert saved.status_code == 201, saved.text
    assert local_client.post(saved_url, json=body).json() == saved.json()
    assert local_client.post(other + "/software-assessments", json=body).status_code == 404
    assert local_client.get(other + "/software-assessments").json()["total"] == 0
    section = local_client.get(path + "/report?download=true").json()["sections"]["software_assessments"]
    assert section["total"] == 1
    report_item = section["items"][0]
    assert report_item["result"] == result
    assert local_client.get(report_item["inventory_href"]).status_code == 200
    assert local_client.get(report_item["advisory_href"]).content == payload
    db.execute(advisory_revisions.update().values(entry_index=1))
    db.commit()
    assert local_client.post(url, json=body).status_code == 409
    assert local_client.post(saved_url, json=body).status_code == 409
    db.execute(advisory_revisions.update().values(entry_index=0))
    db.execute(evidence.update().where(evidence.c.id == item.evidence_id).values(payload_bytes=b"changed"))
    db.commit()
    assert local_client.post(url, json=body).status_code == 409
    assert local_client.patch(path + "/archive", json={"archived": True}).status_code == 204
    assert local_client.get(saved_url).json()["total"] == 1
    assert local_client.post(saved_url, json=body).status_code == 409
    assert local_client.post(path + "/permanent-deletion", json={"domain": "example.test"}).status_code == 204
    assert db.scalar(sa.select(sa.func.count()).select_from(saved_assessments)) == 0
    assert local_client.get(report_item["advisory_href"]).content == payload
