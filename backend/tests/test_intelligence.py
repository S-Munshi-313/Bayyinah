from datetime import datetime, timezone, timedelta

from app.models.entities import Source, IntelligenceItem


def create_test_source(db):
    source = Source(
        name="Test Intelligence Source",
        source_type="test",
        is_active=True,
    )
    db.add(source)
    db.commit()
    db.refresh(source)
    return source


def create_test_item(db, source_id, title, collected_at=None):
    item = IntelligenceItem(
        source_id=source_id,
        external_id=f"TEST-{title}",
        title=title,
        content=f"Content for {title}",
        content_type="vulnerability",
        verification_status="unverified",
        tags=["test"],
        collected_at=collected_at or datetime.now(timezone.utc),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def test_intelligence_list_returns_items(client, db):
    source = create_test_source(db)

    create_test_item(db, source.id, "Test CVE One")
    create_test_item(db, source.id, "Test CVE Two")

    response = client.get("/api/v1/intelligence/")

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 2
    assert len(data["items"]) == 2
    assert data["limit"] == 20


def test_intelligence_list_returns_newest_first(client, db):
    source = create_test_source(db)

    older = datetime.now(timezone.utc) - timedelta(days=2)
    newer = datetime.now(timezone.utc)

    create_test_item(db, source.id, "Older Intelligence", older)
    create_test_item(db, source.id, "Newer Intelligence", newer)

    response = client.get("/api/v1/intelligence/")

    assert response.status_code == 200

    items = response.json()["items"]

    assert items[0]["title"] == "Newer Intelligence"
    assert items[1]["title"] == "Older Intelligence"


def test_intelligence_list_supports_pagination(client, db):
    source = create_test_source(db)

    create_test_item(db, source.id, "CVE One")
    create_test_item(db, source.id, "CVE Two")
    create_test_item(db, source.id, "CVE Three")

    response = client.get(
        "/api/v1/intelligence/?skip=1&limit=1"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 3
    assert data["skip"] == 1
    assert data["limit"] == 1
    assert len(data["items"]) == 1


def test_intelligence_detail_returns_item(client, db):
    source = create_test_source(db)
    item = create_test_item(db, source.id, "CVE Detail Test")

    response = client.get(
        f"/api/v1/intelligence/{item.id}"
    )

    assert response.status_code == 200
    assert response.json()["id"] == item.id
    assert response.json()["title"] == "CVE Detail Test"


def test_intelligence_detail_returns_404_for_missing_item(client):
    response = client.get("/api/v1/intelligence/99999")

    assert response.status_code == 404


def test_intelligence_list_returns_empty_result(client):
    response = client.get("/api/v1/intelligence/")

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 0
    assert data["items"] == []

def test_intelligence_filter_by_source(client, db):
    source_one = create_test_source(db)
    source_two = Source(
        name="Second Test Source",
        source_type="test",
        is_active=True,
    )
    db.add(source_two)
    db.commit()
    db.refresh(source_two)

    create_test_item(db, source_one.id, "Source One CVE")
    create_test_item(db, source_two.id, "Source Two CVE")

    response = client.get(
        f"/api/v1/intelligence/?source_id={source_one.id}"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["items"][0]["source_id"] == source_one.id


def test_intelligence_filter_by_content_type(client, db):
    source = create_test_source(db)

    create_test_item(db, source.id, "Vulnerability Record")

    general_item = create_test_item(
        db, source.id, "General Record"
    )
    general_item.content_type = "general"
    db.commit()

    response = client.get(
        "/api/v1/intelligence/?content_type=vulnerability"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["items"][0]["content_type"] == "vulnerability"


def test_intelligence_filter_by_verification_status(client, db):
    source = create_test_source(db)

    create_test_item(db, source.id, "Unverified Record")

    verified_item = create_test_item(
        db, source.id, "Verified Record"
    )
    verified_item.verification_status = "verified"
    db.commit()

    response = client.get(
        "/api/v1/intelligence/?verification_status=verified"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["items"][0]["verification_status"] == "verified"


def test_intelligence_search_matches_title(client, db):
    source = create_test_source(db)

    create_test_item(
        db, source.id, "CVE-2026-12345 Example"
    )
    create_test_item(
        db, source.id, "Unrelated Intelligence"
    )

    response = client.get(
        "/api/v1/intelligence/?q=CVE-2026"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert "CVE-2026" in data["items"][0]["title"]


def test_intelligence_search_matches_content(client, db):
    source = create_test_source(db)

    item = create_test_item(
        db, source.id, "Example Vulnerability"
    )
    item.content = "This record mentions a distinctive keyword."
    db.commit()

    response = client.get(
        "/api/v1/intelligence/?q=distinctive"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["items"][0]["id"] == item.id


def test_intelligence_search_is_case_insensitive(client, db):
    source = create_test_source(db)

    create_test_item(
        db, source.id, "Critical Vulnerability"
    )

    response = client.get(
        "/api/v1/intelligence/?q=critical"
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1


def test_intelligence_filter_and_search_can_be_combined(client, db):
    source = create_test_source(db)

    create_test_item(
        db, source.id, "Matching Vulnerability"
    )

    general_item = create_test_item(
        db, source.id, "Matching General Record"
    )
    general_item.content_type = "general"
    db.commit()

    response = client.get(
        "/api/v1/intelligence/"
        "?content_type=vulnerability&q=Matching"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["items"][0]["content_type"] == "vulnerability"