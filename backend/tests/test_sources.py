def create_test_connector(client):
    response = client.post(
        "/api/v1/connectors/",
        json={
            "name": "NVD",
            "description": "NVD connector",
            "enabled": True,
        },
    )

    return response.json()["id"]


def test_create_source(client):
    connector_id = create_test_connector(client)

    response = client.post(
        "/api/v1/sources/",
        json={
            "name": "NVD CVE Feed",
            "source_type": "vulnerability_database",
            "base_url": "https://nvd.nist.gov/",
            "description": "Public vulnerability intelligence source",
            "is_active": True,
            "connector_id": connector_id,
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["name"] == "NVD CVE Feed"
    assert data["source_type"] == "vulnerability_database"
    assert data["connector_id"] == connector_id


def test_list_sources(client):
    connector_id = create_test_connector(client)

    client.post(
        "/api/v1/sources/",
        json={
            "name": "NVD CVE Feed",
            "source_type": "vulnerability_database",
            "base_url": "https://nvd.nist.gov/",
            "description": "NVD public source",
            "is_active": True,
            "connector_id": connector_id,
        },
    )

    response = client.get("/api/v1/sources/")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["name"] == "NVD CVE Feed"


def test_get_source(client):
    connector_id = create_test_connector(client)

    create_response = client.post(
        "/api/v1/sources/",
        json={
            "name": "NVD CVE Feed",
            "source_type": "vulnerability_database",
            "base_url": "https://nvd.nist.gov/",
            "description": "NVD public source",
            "is_active": True,
            "connector_id": connector_id,
        },
    )

    source_id = create_response.json()["id"]

    response = client.get(
        f"/api/v1/sources/{source_id}"
    )

    assert response.status_code == 200
    assert response.json()["name"] == "NVD CVE Feed"


def test_update_source(client):
    connector_id = create_test_connector(client)

    create_response = client.post(
        "/api/v1/sources/",
        json={
            "name": "NVD CVE Feed",
            "source_type": "vulnerability_database",
            "base_url": "https://nvd.nist.gov/",
            "description": "NVD public source",
            "is_active": True,
            "connector_id": connector_id,
        },
    )

    source_id = create_response.json()["id"]

    response = client.patch(
        f"/api/v1/sources/{source_id}",
        json={"is_active": False},
    )

    assert response.status_code == 200
    assert response.json()["is_active"] is False


def test_get_missing_source(client):
    response = client.get("/api/v1/sources/9999")

    assert response.status_code == 404


def test_create_source_with_invalid_connector(client):
    response = client.post(
        "/api/v1/sources/",
        json={
            "name": "Invalid Source",
            "source_type": "vulnerability_database",
            "base_url": "https://example.com/",
            "description": "Test invalid connector reference",
            "is_active": True,
            "connector_id": 9999,
        },
    )

    assert response.status_code == 404


def test_create_source_without_connector(client):
    response = client.post(
        "/api/v1/sources/",
        json={
            "name": "Independent Public Source",
            "source_type": "public_database",
            "base_url": "https://example.com/",
            "description": "Source without an associated connector",
            "is_active": True,
            "connector_id": None,
        },
    )

    assert response.status_code == 201
    assert response.json()["connector_id"] is None