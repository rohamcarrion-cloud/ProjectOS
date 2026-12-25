"""Upgrade an older tags table that only had ASCII NOCASE uniqueness."""

import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient


def test_old_unicode_duplicates_are_merged_on_startup(
    tmp_path: Path, monkeypatch
) -> None:
    db_path = tmp_path / "legacy.db"
    connection = sqlite3.connect(db_path)
    connection.executescript(
        """
        CREATE TABLE tags (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL COLLATE NOCASE,
            created_at TEXT NOT NULL,
            UNIQUE (name)
        );
        CREATE TABLE focus_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            focus_date TEXT NOT NULL,
            completed INTEGER NOT NULL DEFAULT 0,
            position INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE focus_item_tags (
            focus_item_id INTEGER NOT NULL,
            tag_id INTEGER NOT NULL,
            PRIMARY KEY (focus_item_id, tag_id)
        );
        INSERT INTO tags (name, created_at) VALUES ('École', '2026-12-25T00:00:00+00:00');
        INSERT INTO tags (name, created_at) VALUES ('école', '2026-12-25T00:00:01+00:00');
        INSERT INTO focus_items
            (title, focus_date, completed, position, created_at, updated_at)
        VALUES
            ('One', '2026-12-25', 0, 0, '2026-12-25T00:00:00+00:00', '2026-12-25T00:00:00+00:00'),
            ('Two', '2026-12-25', 0, 1, '2026-12-25T00:00:00+00:00', '2026-12-25T00:00:00+00:00');
        INSERT INTO focus_item_tags (focus_item_id, tag_id) VALUES (1, 1), (2, 2);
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
        items = client.get("/api/today?date=2026-12-25").json()["items"]

    assert len(tags) == 1
    assert tags[0]["name"] == "École"
    assert items[0]["tags"][0]["id"] == items[1]["tags"][0]["id"]
    assert items[0]["tags"][0]["name"] == "École"
