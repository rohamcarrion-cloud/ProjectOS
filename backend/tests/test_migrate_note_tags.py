"""Unicode tag migration must keep note tag links as well as other links."""

import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient


def test_legacy_unicode_duplicates_keep_note_tag_links(
    tmp_path: Path, monkeypatch
) -> None:
    db_path = tmp_path / "legacy-notes.db"
    connection = sqlite3.connect(db_path)
    connection.executescript(
        """
        CREATE TABLE tags (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL COLLATE NOCASE,
            created_at TEXT NOT NULL,
            UNIQUE (name)
        );
        CREATE TABLE notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            body TEXT NOT NULL DEFAULT '',
            position INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE note_tags (
            note_id INTEGER NOT NULL,
            tag_id INTEGER NOT NULL,
            PRIMARY KEY (note_id, tag_id)
        );
        INSERT INTO tags (name, created_at) VALUES ('École', '2026-12-25T00:00:00+00:00');
        INSERT INTO tags (name, created_at) VALUES ('école', '2026-12-25T00:00:01+00:00');
        INSERT INTO notes
            (title, body, position, created_at, updated_at)
        VALUES
            ('One', 'Body one', 0, '2026-12-25T00:00:00+00:00', '2026-12-25T00:00:00+00:00'),
            ('Two', 'Body two', 1, '2026-12-25T00:00:00+00:00', '2026-12-25T00:00:00+00:00');
        INSERT INTO note_tags (note_id, tag_id) VALUES (1, 1), (2, 2);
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
        notes = client.get("/api/notes").json()["items"]

    assert len(tags) == 1
    assert tags[0]["name"] == "École"
    assert notes[0]["tags"][0]["id"] == notes[1]["tags"][0]["id"]
    assert notes[0]["tags"][0]["name"] == "École"
    assert notes[1]["tags"][0]["name"] == "École"
