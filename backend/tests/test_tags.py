"""Tests for shared tags and attaching them to focus items."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from fastapi.testclient import TestClient


TODAY = "2026-12-25"


def create_item(client: TestClient, title: str = "Focus") -> dict:
    response = client.post(
        "/api/today/items",
        json={"title": title, "date": TODAY},
    )
    assert response.status_code == 201
    return response.json()


def test_create_item_with_tags(client: TestClient) -> None:
    response = client.post(
        "/api/today/items",
        json={"title": "Review notes", "date": TODAY, "tags": ["work", "deep"]},
    )
    assert response.status_code == 201
    names = [tag["name"] for tag in response.json()["tags"]]
    assert names == ["deep", "work"]


def test_add_and_remove_tag_on_item(client: TestClient) -> None:
    item = create_item(client)
    added = client.post(
        f"/api/today/items/{item['id']}/tags",
        json={"name": "home"},
    )
    assert added.status_code == 200
    tags = added.json()["tags"]
    assert len(tags) == 1
    assert tags[0]["name"] == "home"

    removed = client.delete(
        f"/api/today/items/{item['id']}/tags/{tags[0]['id']}"
    )
    assert removed.status_code == 200
    assert removed.json()["tags"] == []


def test_same_tag_name_is_reused_case_insensitively(client: TestClient) -> None:
    first = create_item(client, "First")
    second = create_item(client, "Second")

    client.post(f"/api/today/items/{first['id']}/tags", json={"name": "Project"})
    client.post(f"/api/today/items/{second['id']}/tags", json={"name": "project"})

    tags = client.get("/api/tags").json()
    assert len(tags) == 1
    assert tags[0]["name"] == "Project"

    listed = client.get(f"/api/today?date={TODAY}").json()["items"]
    assert listed[0]["tags"][0]["id"] == listed[1]["tags"][0]["id"]


def test_unicode_tag_names_reuse_the_first_spelling(client: TestClient) -> None:
    first = create_item(client, "First")
    second = create_item(client, "Second")

    client.post(f"/api/today/items/{first['id']}/tags", json={"name": "École"})
    attached = client.post(
        f"/api/today/items/{second['id']}/tags",
        json={"name": "école"},
    )
    assert attached.status_code == 200
    assert attached.json()["tags"] == [{"id": attached.json()["tags"][0]["id"], "name": "École"}]

    tags = client.get("/api/tags").json()
    assert len(tags) == 1
    assert tags[0]["name"] == "École"

    listed = client.get(f"/api/today?date={TODAY}").json()["items"]
    assert listed[0]["tags"][0]["id"] == listed[1]["tags"][0]["id"]
    assert [tag["name"] for tag in listed[0]["tags"]] == ["École"]
    assert [tag["name"] for tag in listed[1]["tags"]] == ["École"]


def test_replacing_tags_deduplicates_unicode_case(
    client: TestClient,
) -> None:
    item = create_item(client)
    updated = client.patch(
        f"/api/today/items/{item['id']}",
        json={"tags": ["École", "école"]},
    )
    assert updated.status_code == 200
    assert [tag["name"] for tag in updated.json()["tags"]] == ["École"]


def test_concurrent_tag_creation_reuses_one_row(client: TestClient, db_path) -> None:
    from app.db import connect
    from app.tags import get_or_create_tag

    barrier = Barrier(2)

    def create_shared_tag() -> tuple[int, str]:
        connection = connect()
        try:
            barrier.wait(timeout=5)
            tag = get_or_create_tag(connection, "shared")
            connection.commit()
            return tag["id"], tag["name"]
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: create_shared_tag(), range(2)))

    assert results[0][0] == results[1][0]
    assert {name for _, name in results} == {"shared"}

    tags = client.get("/api/tags").json()
    assert len(tags) == 1
    assert tags[0]["name"] == "shared"


def test_replacing_tags_on_edit(client: TestClient) -> None:
    item = create_item(client)
    client.post(f"/api/today/items/{item['id']}/tags", json={"name": "old"})

    updated = client.patch(
        f"/api/today/items/{item['id']}",
        json={"tags": ["new", "keep"]},
    )
    assert updated.status_code == 200
    names = [tag["name"] for tag in updated.json()["tags"]]
    assert names == ["keep", "new"]


def test_empty_tag_is_rejected(client: TestClient) -> None:
    item = create_item(client)
    response = client.post(
        f"/api/today/items/{item['id']}/tags",
        json={"name": "   "},
    )
    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()


def test_removing_a_missing_tag_returns_404(client: TestClient) -> None:
    item = create_item(client)
    response = client.delete(f"/api/today/items/{item['id']}/tags/1")
    assert response.status_code == 404


def test_deleting_an_item_removes_its_tag_links(client: TestClient, db_path) -> None:
    item = create_item(client)
    client.post(f"/api/today/items/{item['id']}/tags", json={"name": "temp"})
    client.delete(f"/api/today/items/{item['id']}")

    import sqlite3

    connection = sqlite3.connect(db_path)
    links = connection.execute("SELECT * FROM focus_item_tags").fetchall()
    tags = connection.execute("SELECT name FROM tags").fetchall()
    connection.close()

    assert links == []
    # Unused tag names stay in the shared table so later items can reuse them.
    assert tags == [("temp",)]
