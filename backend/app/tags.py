"""Shared tag helpers.

Tags live in one table so later modules can reuse the same names.
This slice only attaches tags to focus items, through focus_item_tags.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

MAX_TAG_LENGTH = 40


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


def tags_for_focus_item(connection: sqlite3.Connection, item_id: int) -> list[dict]:
    rows = connection.execute(
        """
        SELECT tags.id, tags.name
        FROM tags
        JOIN focus_item_tags ON focus_item_tags.tag_id = tags.id
        WHERE focus_item_tags.focus_item_id = ?
        ORDER BY tags.name_key
        """,
        (item_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def attach_tag_to_focus_item(
    connection: sqlite3.Connection, item_id: int, raw_name: str
) -> dict:
    tag = get_or_create_tag(connection, raw_name)
    connection.execute(
        """
        INSERT OR IGNORE INTO focus_item_tags (focus_item_id, tag_id)
        VALUES (?, ?)
        """,
        (item_id, tag["id"]),
    )
    return {"id": tag["id"], "name": tag["name"]}


def set_focus_item_tags(
    connection: sqlite3.Connection, item_id: int, names: list[str]
) -> list[dict]:
    connection.execute(
        "DELETE FROM focus_item_tags WHERE focus_item_id = ?",
        (item_id,),
    )
    attached: list[dict] = []
    seen: set[str] = set()
    for raw_name in names:
        tag = attach_tag_to_focus_item(connection, item_id, raw_name)
        key = tag_key(tag["name"])
        if key in seen:
            continue
        seen.add(key)
        attached.append(tag)
    attached.sort(key=lambda tag: tag_key(tag["name"]))
    return attached


def detach_tag_from_focus_item(
    connection: sqlite3.Connection, item_id: int, tag_id: int
) -> bool:
    cursor = connection.execute(
        """
        DELETE FROM focus_item_tags
        WHERE focus_item_id = ? AND tag_id = ?
        """,
        (item_id, tag_id),
    )
    return cursor.rowcount > 0
