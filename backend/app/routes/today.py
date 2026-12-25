"""Today: the daily focus list and its tags."""

from __future__ import annotations

import sqlite3
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Response

from app.db import get_db
from app.schemas import (
    FocusItemCreate,
    FocusItemOut,
    FocusItemUpdate,
    TagAttach,
    TagOut,
    TodayOut,
)
from app.tags import (
    TagError,
    attach_tag_to_focus_item,
    detach_tag_from_focus_item,
    list_tags,
    set_focus_item_tags,
    tags_for_focus_item,
    utc_now,
)

router = APIRouter()

MAX_TITLE_LENGTH = 200


def parse_focus_date(value: str | None) -> str:
    if value is None or value == "":
        return date.today().isoformat()
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError as exc:
        raise HTTPException(
            status_code=400, detail="Date must be YYYY-MM-DD."
        ) from exc


def item_or_404(connection: sqlite3.Connection, item_id: int) -> sqlite3.Row:
    row = connection.execute(
        """
        SELECT id, title, focus_date, completed, position, created_at, updated_at
        FROM focus_items
        WHERE id = ?
        """,
        (item_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Focus item not found.")
    return row


def serialize_item(connection: sqlite3.Connection, row: sqlite3.Row) -> FocusItemOut:
    return FocusItemOut(
        id=row["id"],
        title=row["title"],
        focus_date=row["focus_date"],
        completed=bool(row["completed"]),
        position=row["position"],
        tags=[TagOut(**tag) for tag in tags_for_focus_item(connection, row["id"])],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def touch_item(connection: sqlite3.Connection, item_id: int) -> None:
    connection.execute(
        "UPDATE focus_items SET updated_at = ? WHERE id = ?",
        (utc_now(), item_id),
    )


@router.get("/api/today", response_model=TodayOut)
def get_today(
    date_value: str | None = Query(default=None, alias="date"),
    connection: sqlite3.Connection = Depends(get_db),
) -> TodayOut:
    focus_date = parse_focus_date(date_value)
    rows = connection.execute(
        """
        SELECT id, title, focus_date, completed, position, created_at, updated_at
        FROM focus_items
        WHERE focus_date = ?
        ORDER BY position, id
        """,
        (focus_date,),
    ).fetchall()
    return TodayOut(
        date=focus_date,
        items=[serialize_item(connection, row) for row in rows],
    )


@router.post("/api/today/items", response_model=FocusItemOut, status_code=201)
def create_focus_item(
    payload: FocusItemCreate,
    connection: sqlite3.Connection = Depends(get_db),
) -> FocusItemOut:
    focus_date = parse_focus_date(payload.date)
    now = utc_now()
    next_position = connection.execute(
        """
        SELECT COALESCE(MAX(position), -1) + 1
        FROM focus_items
        WHERE focus_date = ?
        """,
        (focus_date,),
    ).fetchone()[0]

    cursor = connection.execute(
        """
        INSERT INTO focus_items
            (title, focus_date, completed, position, created_at, updated_at)
        VALUES (?, ?, 0, ?, ?, ?)
        """,
        (payload.title, focus_date, next_position, now, now),
    )
    item_id = cursor.lastrowid
    assert item_id is not None

    try:
        if payload.tags:
            set_focus_item_tags(connection, item_id, payload.tags)
    except TagError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return serialize_item(connection, item_or_404(connection, item_id))


@router.patch("/api/today/items/{item_id}", response_model=FocusItemOut)
def update_focus_item(
    item_id: int,
    payload: FocusItemUpdate,
    connection: sqlite3.Connection = Depends(get_db),
) -> FocusItemOut:
    item_or_404(connection, item_id)

    if payload.title is not None:
        if len(payload.title) > MAX_TITLE_LENGTH:
            raise HTTPException(status_code=400, detail="Title is too long.")
        connection.execute(
            "UPDATE focus_items SET title = ?, updated_at = ? WHERE id = ?",
            (payload.title, utc_now(), item_id),
        )

    if payload.completed is not None:
        connection.execute(
            "UPDATE focus_items SET completed = ?, updated_at = ? WHERE id = ?",
            (1 if payload.completed else 0, utc_now(), item_id),
        )

    if payload.tags is not None:
        try:
            set_focus_item_tags(connection, item_id, payload.tags)
        except TagError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        touch_item(connection, item_id)

    return serialize_item(connection, item_or_404(connection, item_id))


@router.delete("/api/today/items/{item_id}", status_code=204)
def delete_focus_item(
    item_id: int,
    connection: sqlite3.Connection = Depends(get_db),
) -> Response:
    item_or_404(connection, item_id)
    connection.execute("DELETE FROM focus_items WHERE id = ?", (item_id,))
    return Response(status_code=204)


@router.post(
    "/api/today/items/{item_id}/tags",
    response_model=FocusItemOut,
)
def add_tag_to_item(
    item_id: int,
    payload: TagAttach,
    connection: sqlite3.Connection = Depends(get_db),
) -> FocusItemOut:
    item_or_404(connection, item_id)
    try:
        attach_tag_to_focus_item(connection, item_id, payload.name)
    except TagError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    touch_item(connection, item_id)
    return serialize_item(connection, item_or_404(connection, item_id))


@router.delete(
    "/api/today/items/{item_id}/tags/{tag_id}",
    response_model=FocusItemOut,
)
def remove_tag_from_item(
    item_id: int,
    tag_id: int,
    connection: sqlite3.Connection = Depends(get_db),
) -> FocusItemOut:
    item_or_404(connection, item_id)
    removed = detach_tag_from_focus_item(connection, item_id, tag_id)
    if not removed:
        raise HTTPException(status_code=404, detail="Tag is not on this item.")
    touch_item(connection, item_id)
    return serialize_item(connection, item_or_404(connection, item_id))


@router.get("/api/tags", response_model=list[TagOut])
def get_tags(connection: sqlite3.Connection = Depends(get_db)) -> list[TagOut]:
    return [TagOut(id=row["id"], name=row["name"]) for row in list_tags(connection)]
