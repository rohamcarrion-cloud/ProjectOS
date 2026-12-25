"""Unicode tag migration must keep task tag links as well as Today links."""

import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient


def test_legacy_unicode_duplicates_keep_task_tag_links(
    tmp_path: Path, monkeypatch
) -> None:
    db_path = tmp_path / "legacy-tasks.db"
    connection = sqlite3.connect(db_path)
    connection.executescript(
        """
        CREATE TABLE tags (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL COLLATE NOCASE,
            created_at TEXT NOT NULL,
            UNIQUE (name)
        );
        CREATE TABLE tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            completed INTEGER NOT NULL DEFAULT 0,
            position INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE task_tags (
            task_id INTEGER NOT NULL,
            tag_id INTEGER NOT NULL,
            PRIMARY KEY (task_id, tag_id)
        );
        INSERT INTO tags (name, created_at) VALUES ('École', '2026-12-25T00:00:00+00:00');
        INSERT INTO tags (name, created_at) VALUES ('école', '2026-12-25T00:00:01+00:00');
        INSERT INTO tasks
            (title, completed, position, created_at, updated_at)
        VALUES
            ('One', 0, 0, '2026-12-25T00:00:00+00:00', '2026-12-25T00:00:00+00:00'),
            ('Two', 0, 1, '2026-12-25T00:00:00+00:00', '2026-12-25T00:00:00+00:00');
        INSERT INTO task_tags (task_id, tag_id) VALUES (1, 1), (2, 2);
        """
    )
    connection.commit()
    connection.close()

    monkeypatch.setenv("PROJECTOS_DB", str(db_path))
    from app.db import init_db
    from app.main import app

    init_db()
    with TestClient(app) as client:
        tags = client.get("/api/tags").json()
        tasks = client.get("/api/tasks").json()["items"]

    assert len(tags) == 1
    assert tags[0]["name"] == "École"
    assert tasks[0]["tags"][0]["id"] == tasks[1]["tags"][0]["id"]
    assert tasks[0]["tags"][0]["name"] == "École"
    assert tasks[1]["tags"][0]["name"] == "École"
