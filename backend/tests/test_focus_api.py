"""API tests for the daily focus list."""

from fastapi.testclient import TestClient


TODAY = "2026-12-25"


def test_health(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_and_list_today_items(client: TestClient) -> None:
    created = client.post(
        "/api/today/items",
        json={"title": "Write the architecture note", "date": TODAY},
    )
    assert created.status_code == 201
    body = created.json()
    assert body["title"] == "Write the architecture note"
    assert body["focus_date"] == TODAY
    assert body["completed"] is False
    assert body["tags"] == []

    listed = client.get(f"/api/today?date={TODAY}")
    assert listed.status_code == 200
    payload = listed.json()
    assert payload["date"] == TODAY
    assert len(payload["items"]) == 1
    assert payload["items"][0]["id"] == body["id"]


def test_items_are_scoped_to_their_date(client: TestClient) -> None:
    client.post("/api/today/items", json={"title": "Today item", "date": TODAY})
    client.post(
        "/api/today/items",
        json={"title": "Tomorrow item", "date": "2026-12-26"},
    )

    today = client.get(f"/api/today?date={TODAY}").json()
    tomorrow = client.get("/api/today?date=2026-12-26").json()
    assert [item["title"] for item in today["items"]] == ["Today item"]
    assert [item["title"] for item in tomorrow["items"]] == ["Tomorrow item"]


def test_edit_complete_and_delete_item(client: TestClient) -> None:
    item_id = client.post(
        "/api/today/items",
        json={"title": "Draft", "date": TODAY},
    ).json()["id"]

    edited = client.patch(
        f"/api/today/items/{item_id}",
        json={"title": "Draft the README"},
    )
    assert edited.status_code == 200
    assert edited.json()["title"] == "Draft the README"

    completed = client.patch(
        f"/api/today/items/{item_id}",
        json={"completed": True},
    )
    assert completed.status_code == 200
    assert completed.json()["completed"] is True

    deleted = client.delete(f"/api/today/items/{item_id}")
    assert deleted.status_code == 204

    listed = client.get(f"/api/today?date={TODAY}").json()
    assert listed["items"] == []


def test_blank_title_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/api/today/items",
        json={"title": "   ", "date": TODAY},
    )
    assert response.status_code == 422


def test_missing_item_returns_404(client: TestClient) -> None:
    response = client.patch("/api/today/items/999", json={"title": "Nope"})
    assert response.status_code == 404


def test_focus_items_persist_in_sqlite(client: TestClient, db_path) -> None:
    created = client.post(
        "/api/today/items",
        json={"title": "Keep me", "date": TODAY, "tags": ["persist"]},
    )
    assert created.status_code == 201

    # A new connection, like a process restart, should still see the row.
    import sqlite3

    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    row = connection.execute(
        "SELECT title, focus_date FROM focus_items WHERE title = ?",
        ("Keep me",),
    ).fetchone()
    tag = connection.execute(
        """
        SELECT tags.name
        FROM tags
        JOIN focus_item_tags ON focus_item_tags.tag_id = tags.id
        """
    ).fetchone()
    connection.close()

    assert row is not None
    assert row["title"] == "Keep me"
    assert row["focus_date"] == TODAY
    assert tag is not None
    assert tag["name"] == "persist"
