"""API tests for the standing task list."""

from fastapi.testclient import TestClient


def test_create_and_list_tasks(client: TestClient) -> None:
    created = client.post(
        "/api/tasks",
        json={"title": "Write the Tasks architecture note"},
    )
    assert created.status_code == 201
    body = created.json()
    assert body["title"] == "Write the Tasks architecture note"
    assert body["completed"] is False
    assert body["tags"] == []

    listed = client.get("/api/tasks")
    assert listed.status_code == 200
    payload = listed.json()
    assert len(payload["items"]) == 1
    assert payload["items"][0]["id"] == body["id"]


def test_edit_complete_and_delete_task(client: TestClient) -> None:
    task_id = client.post("/api/tasks", json={"title": "Draft"}).json()["id"]

    edited = client.patch(f"/api/tasks/{task_id}", json={"title": "Draft the README"})
    assert edited.status_code == 200
    assert edited.json()["title"] == "Draft the README"

    completed = client.patch(f"/api/tasks/{task_id}", json={"completed": True})
    assert completed.status_code == 200
    assert completed.json()["completed"] is True

    deleted = client.delete(f"/api/tasks/{task_id}")
    assert deleted.status_code == 204

    listed = client.get("/api/tasks").json()
    assert listed["items"] == []


def test_blank_task_title_is_rejected(client: TestClient) -> None:
    response = client.post("/api/tasks", json={"title": "   "})
    assert response.status_code == 422


def test_missing_task_returns_404(client: TestClient) -> None:
    response = client.patch("/api/tasks/999", json={"title": "Nope"})
    assert response.status_code == 404


def test_tasks_persist_in_sqlite(client: TestClient, db_path) -> None:
    created = client.post(
        "/api/tasks",
        json={"title": "Keep me", "tags": ["persist"]},
    )
    assert created.status_code == 201

    # A new connection, like a process restart, should still see the row.
    import sqlite3

    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    row = connection.execute(
        "SELECT title FROM tasks WHERE title = ?",
        ("Keep me",),
    ).fetchone()
    tag = connection.execute(
        """
        SELECT tags.name
        FROM tags
        JOIN task_tags ON task_tags.tag_id = tags.id
        """
    ).fetchone()
    connection.close()

    assert row is not None
    assert row["title"] == "Keep me"
    assert tag is not None
    assert tag["name"] == "persist"


def test_today_and_tasks_are_separate_lists(client: TestClient) -> None:
    client.post(
        "/api/today/items",
        json={"title": "Today only", "date": "2026-12-25"},
    )
    client.post("/api/tasks", json={"title": "Standing task"})

    today = client.get("/api/today?date=2026-12-25").json()
    tasks = client.get("/api/tasks").json()
    assert [item["title"] for item in today["items"]] == ["Today only"]
    assert [item["title"] for item in tasks["items"]] == ["Standing task"]
