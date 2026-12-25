"""Shared tag helpers.

Tags live in one table so later modules can reuse the same names.
Today attaches tags through focus_item_tags. Tasks attaches them
through task_tags. Notes attaches them through note_tags.
All three junction tables use the helpers below.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

MAX_TAG_LENGTH = 40

# Junction table and owner column for each module that can carry tags.
# Values are fixed strings from this file, never request input.
_FOCUS_ITEM_TAGS = ("focus_item_tags", "focus_item_id")
_TASK_TAGS = ("task_tags", "task_id")
_NOTE_TAGS = ("note_tags", "note_id")


class TagError(ValueError):
    """Raised when a tag name cannot be stored."""


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def normalize_tag_name(raw: str) -> str:
    name = " ".join(raw.strip().split())
    if not name:
        raise TagError("Tag name cannot be empty.")
    if len(name) > MAX_TAG_LENGTH:
        raise TagError(f"Tag name must be {MAX_TAG_LENGTH} characters or fewer.")
    return name


def tag_key(name: str) -> str:
    """Unicode-aware identity key. Display spelling stays in `name`."""
    return name.casefold()


def get_or_create_tag(connection: sqlite3.Connection, raw_name: str) -> sqlite3.Row:
    name = normalize_tag_name(raw_name)
    key = tag_key(name)
    # Insert first and ignore a unique-key conflict. Two requests can both
    # decide the tag is missing; the second insert then reuses the first row
    # instead of raising IntegrityError.
    connection.execute(
        """
        INSERT INTO tags (name, name_key, created_at)
        VALUES (?, ?, ?)
        ON CONFLICT(name_key) DO NOTHING
        """,
        (name, key, utc_now()),
    )
    existing = connection.execute(
        "SELECT id, name, created_at FROM tags WHERE name_key = ?",
        (key,),
    ).fetchone()
    assert existing is not None
    return existing


def list_tags(connection: sqlite3.Connection) -> list[dict]:
    rows = connection.execute(
        "SELECT id, name, created_at FROM tags ORDER BY name_key"
    ).fetchall()
    return [dict(row) for row in rows]


def _tags_for(
    connection: sqlite3.Connection,
    junction: tuple[str, str],
    item_id: int,
) -> list[dict]:
    table, column = junction
    rows = connection.execute(
        f"""
        SELECT tags.id, tags.name
        FROM tags
        JOIN {table} ON {table}.tag_id = tags.id
        WHERE {table}.{column} = ?
        ORDER BY tags.name_key
        """,
        (item_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def _attach_tag(
    connection: sqlite3.Connection,
    junction: tuple[str, str],
    item_id: int,
    raw_name: str,
) -> dict:
    table, column = junction
    tag = get_or_create_tag(connection, raw_name)
    connection.execute(
        f"""
        INSERT OR IGNORE INTO {table} ({column}, tag_id)
        VALUES (?, ?)
        """,
        (item_id, tag["id"]),
    )
    return {"id": tag["id"], "name": tag["name"]}


def _set_tags(
    connection: sqlite3.Connection,
    junction: tuple[str, str],
    item_id: int,
    names: list[str],
) -> list[dict]:
    table, column = junction
    connection.execute(
        f"DELETE FROM {table} WHERE {column} = ?",
        (item_id,),
    )
    attached: list[dict] = []
    seen: set[str] = set()
    for raw_name in names:
        tag = _attach_tag(connection, junction, item_id, raw_name)
        key = tag_key(tag["name"])
        if key in seen:
            continue
        seen.add(key)
        attached.append(tag)
    attached.sort(key=lambda tag: tag_key(tag["name"]))
    return attached


def _detach_tag(
    connection: sqlite3.Connection,
    junction: tuple[str, str],
    item_id: int,
    tag_id: int,
) -> bool:
    table, column = junction
    cursor = connection.execute(
        f"""
        DELETE FROM {table}
        WHERE {column} = ? AND tag_id = ?
        """,
        (item_id, tag_id),
    )
    return cursor.rowcount > 0


def tags_for_focus_item(connection: sqlite3.Connection, item_id: int) -> list[dict]:
    return _tags_for(connection, _FOCUS_ITEM_TAGS, item_id)


def attach_tag_to_focus_item(
    connection: sqlite3.Connection, item_id: int, raw_name: str
) -> dict:
    return _attach_tag(connection, _FOCUS_ITEM_TAGS, item_id, raw_name)


def set_focus_item_tags(
    connection: sqlite3.Connection, item_id: int, names: list[str]
) -> list[dict]:
    return _set_tags(connection, _FOCUS_ITEM_TAGS, item_id, names)


def detach_tag_from_focus_item(
    connection: sqlite3.Connection, item_id: int, tag_id: int
) -> bool:
    return _detach_tag(connection, _FOCUS_ITEM_TAGS, item_id, tag_id)


def tags_for_task(connection: sqlite3.Connection, task_id: int) -> list[dict]:
    return _tags_for(connection, _TASK_TAGS, task_id)


def attach_tag_to_task(
    connection: sqlite3.Connection, task_id: int, raw_name: str
) -> dict:
    return _attach_tag(connection, _TASK_TAGS, task_id, raw_name)


def set_task_tags(
    connection: sqlite3.Connection, task_id: int, names: list[str]
) -> list[dict]:
    return _set_tags(connection, _TASK_TAGS, task_id, names)


def detach_tag_from_task(
    connection: sqlite3.Connection, task_id: int, tag_id: int
) -> bool:
    return _detach_tag(connection, _TASK_TAGS, task_id, tag_id)


def tags_for_note(connection: sqlite3.Connection, note_id: int) -> list[dict]:
    return _tags_for(connection, _NOTE_TAGS, note_id)


def attach_tag_to_note(
    connection: sqlite3.Connection, note_id: int, raw_name: str
) -> dict:
    return _attach_tag(connection, _NOTE_TAGS, note_id, raw_name)


def set_note_tags(
    connection: sqlite3.Connection, note_id: int, names: list[str]
) -> list[dict]:
    return _set_tags(connection, _NOTE_TAGS, note_id, names)


def detach_tag_from_note(
    connection: sqlite3.Connection, note_id: int, tag_id: int
) -> bool:
    return _detach_tag(connection, _NOTE_TAGS, note_id, tag_id)
