"""SQLite connection and schema setup.

The database file lives at backend/data/projectos.db unless PROJECTOS_DB
is set. Tests point PROJECTOS_DB at a temporary file.
"""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Iterator
from pathlib import Path

from app.tags import tag_key

SCHEMA_PATH = Path(__file__).with_name("schema.sql")
DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "projectos.db"


def database_path() -> Path:
    override = os.environ.get("PROJECTOS_DB")
    if override:
        return Path(override)
    return DEFAULT_DB_PATH


def connect() -> sqlite3.Connection:
    path = database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    # FastAPI runs sync dependencies in a thread pool, and the thread that
    # opens a connection is not always the thread that later uses or closes
    # it. Each request still gets its own connection; this flag only allows
    # that hand-off.
    connection = sqlite3.connect(path, check_same_thread=False, timeout=5)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")
    return connection


def _tag_columns(connection: sqlite3.Connection) -> set[str]:
    rows = connection.execute("PRAGMA table_info(tags)").fetchall()
    return {row["name"] for row in rows}


def _table_exists(connection: sqlite3.Connection, name: str) -> bool:
    row = connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
        (name,),
    ).fetchone()
    return row is not None


def _remap_tag_links(
    connection: sqlite3.Connection,
    table: str,
    owner_column: str,
    keep_id: int,
    drop_id: int,
) -> None:
    if not _table_exists(connection, table):
        return
    links = connection.execute(
        f"SELECT {owner_column} FROM {table} WHERE tag_id = ?",
        (drop_id,),
    ).fetchall()
    for link in links:
        connection.execute(
            f"""
            INSERT OR IGNORE INTO {table} ({owner_column}, tag_id)
            VALUES (?, ?)
            """,
            (link[owner_column], keep_id),
        )


def _merge_duplicate_tag(
    connection: sqlite3.Connection, keep_id: int, drop_id: int
) -> None:
    _remap_tag_links(
        connection, "focus_item_tags", "focus_item_id", keep_id, drop_id
    )
    _remap_tag_links(connection, "task_tags", "task_id", keep_id, drop_id)
    _remap_tag_links(connection, "note_tags", "note_id", keep_id, drop_id)
    connection.execute("DELETE FROM tags WHERE id = ?", (drop_id,))


def migrate_tag_keys(connection: sqlite3.Connection) -> None:
    """Add Unicode tag identity to databases created before name_key existed."""
    columns = _tag_columns(connection)
    if not columns or "name_key" in columns:
        return

    connection.execute("ALTER TABLE tags ADD COLUMN name_key TEXT")
    rows = connection.execute(
        "SELECT id, name FROM tags ORDER BY id"
    ).fetchall()
    kept_by_key: dict[str, int] = {}
    for row in rows:
        key = tag_key(row["name"])
        existing_id = kept_by_key.get(key)
        if existing_id is None:
            kept_by_key[key] = row["id"]
            connection.execute(
                "UPDATE tags SET name_key = ? WHERE id = ?",
                (key, row["id"]),
            )
            continue
        _merge_duplicate_tag(connection, existing_id, row["id"])

    connection.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_tags_name_key ON tags (name_key)"
    )


def init_db() -> None:
    schema = SCHEMA_PATH.read_text(encoding="utf-8")
    with connect() as connection:
        connection.executescript(schema)
        migrate_tag_keys(connection)
        connection.commit()


def get_db() -> Iterator[sqlite3.Connection]:
    """FastAPI dependency: one connection per request, committed on success."""
    connection = connect()
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
