"""Tests for attaching shared tags to tasks."""

from fastapi.testclient import TestClient


TODAY = "2026-12-25"


def create_task(client: TestClient, title: str = "Task") -> dict:
    response = client.post("/api/tasks", json={"title": title})
    assert response.status_code == 201
    return response.json()


def test_create_task_with_tags(client: TestClient) -> None:
    response = client.post(
        "/api/tasks",
        json={"title": "Review notes", "tags": ["work", "deep"]},
    )
    assert response.status_code == 201
    names = [tag["name"] for tag in response.json()["tags"]]
    assert names == ["deep", "work"]


def test_add_and_remove_tag_on_task(client: TestClient) -> None:
    task = create_task(client)
    added = client.post(
        f"/api/tasks/{task['id']}/tags",
        json={"name": "home"},
    )
    assert added.status_code == 200
    tags = added.json()["tags"]
    assert len(tags) == 1
    assert tags[0]["name"] == "home"

    removed = client.delete(f"/api/tasks/{task['id']}/tags/{tags[0]['id']}")
    assert removed.status_code == 200
    assert removed.json()["tags"] == []


def test_task_reuses_a_tag_created_on_today(client: TestClient) -> None:
    item = client.post(
        "/api/today/items",
        json={"title": "Focus", "date": TODAY, "tags": ["Project"]},
    ).json()
    task = create_task(client, "Standing")
    client.post(f"/api/tasks/{task['id']}/tags", json={"name": "project"})

    tags = client.get("/api/tags").json()
    assert len(tags) == 1
    assert tags[0]["name"] == "Project"

    listed_task = client.get("/api/tasks").json()["items"][0]
    assert listed_task["tags"][0]["id"] == item["tags"][0]["id"]


def test_task_reuses_unicode_tag_spelling_from_today(client: TestClient) -> None:
    item = client.post(
        "/api/today/items",
        json={"title": "Focus", "date": TODAY, "tags": ["École"]},
    ).json()
    task = create_task(client, "Standing")
    attached = client.post(
        f"/api/tasks/{task['id']}/tags",
        json={"name": "école"},
    )
    assert attached.status_code == 200
    assert attached.json()["tags"] == [
        {"id": item["tags"][0]["id"], "name": "École"}
    ]

    tags = client.get("/api/tags").json()
    assert len(tags) == 1
    assert tags[0]["name"] == "École"


def test_replacing_tags_on_task_edit(client: TestClient) -> None:
    task = create_task(client)
    client.post(f"/api/tasks/{task['id']}/tags", json={"name": "old"})

    updated = client.patch(
        f"/api/tasks/{task['id']}",
        json={"tags": ["new", "keep"]},
    )
    assert updated.status_code == 200
    names = [tag["name"] for tag in updated.json()["tags"]]
    assert names == ["keep", "new"]


def test_empty_task_tag_is_rejected(client: TestClient) -> None:
    task = create_task(client)
    response = client.post(
        f"/api/tasks/{task['id']}/tags",
        json={"name": "   "},
    )
    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()


def test_removing_a_missing_task_tag_returns_404(client: TestClient) -> None:
    task = create_task(client)
    response = client.delete(f"/api/tasks/{task['id']}/tags/1")
    assert response.status_code == 404


def test_deleting_a_task_removes_its_tag_links(client: TestClient, db_path) -> None:
    task = create_task(client)
    client.post(f"/api/tasks/{task['id']}/tags", json={"name": "temp"})
    client.delete(f"/api/tasks/{task['id']}")

    import sqlite3

    connection = sqlite3.connect(db_path)
    links = connection.execute("SELECT * FROM task_tags").fetchall()
    tags = connection.execute("SELECT name FROM tags").fetchall()
    connection.close()

    assert links == []
    # Unused tag names stay in the shared table so later items can reuse them.
    assert tags == [("temp",)]
