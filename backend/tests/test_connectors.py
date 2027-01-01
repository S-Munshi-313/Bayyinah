def test_create_connector(client):
    response = client.post(
        "/api/v1/connectors/",
        json={
            "name": "NVD",
            "description": "National Vulnerability Database connector",
            "enabled": True,
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["name"] == "NVD"
    assert data["enabled"] is True
    assert "id" in data


def test_list_connectors(client):
    client.post(
        "/api/v1/connectors/",
        json={
            "name": "NVD",
            "description": "NVD connector",
            "enabled": True,
        },
    )

    response = client.get("/api/v1/connectors/")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["name"] == "NVD"


def test_get_connector(client):
    create_response = client.post(
        "/api/v1/connectors/",
        json={
            "name": "NVD",
            "description": "NVD connector",
            "enabled": True,
        },
    )

    connector_id = create_response.json()["id"]

    response = client.get(
        f"/api/v1/connectors/{connector_id}"
    )

    assert response.status_code == 200
    assert response.json()["name"] == "NVD"


def test_update_connector(client):
    create_response = client.post(
        "/api/v1/connectors/",
        json={
            "name": "NVD",
            "description": "NVD connector",
            "enabled": True,
        },
    )

    connector_id = create_response.json()["id"]

    response = client.patch(
        f"/api/v1/connectors/{connector_id}",
        json={"enabled": False},
    )

    assert response.status_code == 200
    assert response.json()["enabled"] is False


def test_get_missing_connector(client):
    response = client.get("/api/v1/connectors/9999")

    assert response.status_code == 404


def test_create_connector_with_invalid_name(client):
    response = client.post(
        "/api/v1/connectors/",
        json={
            "name": "A",
            "description": "Invalid short name",
            "enabled": True,
        },
    )

    assert response.status_code == 422