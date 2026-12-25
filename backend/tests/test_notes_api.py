"""API tests for notes."""

from fastapi.testclient import TestClient


def test_create_and_list_notes(client: TestClient) -> None:
    created = client.post(
        "/api/notes",
        json={"title": "Architecture", "body": "Notes live in SQLite."},
    )
    assert created.status_code == 201
    body = created.json()
    assert body["title"] == "Architecture"
    assert body["body"] == "Notes live in SQLite."
    assert body["tags"] == []

    listed = client.get("/api/notes")
    assert listed.status_code == 200
    payload = listed.json()
    assert len(payload["items"]) == 1
    assert payload["items"][0]["id"] == body["id"]


def test_create_note_with_empty_body(client: TestClient) -> None:
    created = client.post("/api/notes", json={"title": "Title only"})
    assert created.status_code == 201
    assert created.json()["body"] == ""


def test_edit_and_delete_note(client: TestClient) -> None:
    note_id = client.post(
        "/api/notes",
        json={"title": "Draft", "body": "First pass"},
    ).json()["id"]

    edited = client.patch(
        f"/api/notes/{note_id}",
        json={"title": "Draft the README", "body": "Second pass"},
    )
    assert edited.status_code == 200
    assert edited.json()["title"] == "Draft the README"
    assert edited.json()["body"] == "Second pass"

    deleted = client.delete(f"/api/notes/{note_id}")
    assert deleted.status_code == 204

    listed = client.get("/api/notes").json()
    assert listed["items"] == []


def test_blank_note_title_is_rejected(client: TestClient) -> None:
    response = client.post("/api/notes", json={"title": "   "})
    assert response.status_code == 422


def test_missing_note_returns_404(client: TestClient) -> None:
    response = client.patch("/api/notes/999", json={"title": "Nope"})
    assert response.status_code == 404


def test_notes_persist_in_sqlite(client: TestClient, db_path) -> None:
    created = client.post(
        "/api/notes",
        json={"title": "Keep me", "body": "Still here", "tags": ["persist"]},
    )
    assert created.status_code == 201

    # A new connection, like a process restart, should still see the row.
    import sqlite3

    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    row = connection.execute(
        "SELECT title, body FROM notes WHERE title = ?",
        ("Keep me",),
    ).fetchone()
    tag = connection.execute(
        """
        SELECT tags.name
        FROM tags
        JOIN note_tags ON note_tags.tag_id = tags.id
        """
    ).fetchone()
    connection.close()

    assert row is not None
    assert row["title"] == "Keep me"
    assert row["body"] == "Still here"
    assert tag is not None
    assert tag["name"] == "persist"


def test_notes_stay_separate_from_today_and_tasks(client: TestClient) -> None:
    client.post(
        "/api/today/items",
        json={"title": "Today only", "date": "2026-12-25"},
    )
    client.post("/api/tasks", json={"title": "Standing task"})
    client.post("/api/notes", json={"title": "A note", "body": "Body"})

    today = client.get("/api/today?date=2026-12-25").json()
    tasks = client.get("/api/tasks").json()
    notes = client.get("/api/notes").json()
    assert [item["title"] for item in today["items"]] == ["Today only"]
    assert [item["title"] for item in tasks["items"]] == ["Standing task"]
    assert [item["title"] for item in notes["items"]] == ["A note"]
