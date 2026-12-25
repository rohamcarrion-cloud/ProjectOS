"""Notes: titled write-ups with a body and shared tags."""

from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Response

from app.db import get_db
from app.schemas import NoteCreate, NoteOut, NoteUpdate, NotesOut, TagAttach, TagOut
from app.tags import (
    TagError,
    attach_tag_to_note,
    detach_tag_from_note,
    set_note_tags,
    tags_for_note,
    utc_now,
)

router = APIRouter()

MAX_TITLE_LENGTH = 200
MAX_BODY_LENGTH = 20000


def note_or_404(connection: sqlite3.Connection, note_id: int) -> sqlite3.Row:
    row = connection.execute(
        """
        SELECT id, title, body, position, created_at, updated_at
        FROM notes
        WHERE id = ?
        """,
        (note_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Note not found.")
    return row


def serialize_note(connection: sqlite3.Connection, row: sqlite3.Row) -> NoteOut:
    return NoteOut(
        id=row["id"],
        title=row["title"],
        body=row["body"],
        position=row["position"],
        tags=[TagOut(**tag) for tag in tags_for_note(connection, row["id"])],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def touch_note(connection: sqlite3.Connection, note_id: int) -> None:
    connection.execute(
        "UPDATE notes SET updated_at = ? WHERE id = ?",
        (utc_now(), note_id),
    )


@router.get("/api/notes", response_model=NotesOut)
def get_notes(connection: sqlite3.Connection = Depends(get_db)) -> NotesOut:
    rows = connection.execute(
        """
        SELECT id, title, body, position, created_at, updated_at
        FROM notes
        ORDER BY position, id
        """
    ).fetchall()
    return NotesOut(items=[serialize_note(connection, row) for row in rows])


@router.post("/api/notes", response_model=NoteOut, status_code=201)
def create_note(
    payload: NoteCreate,
    connection: sqlite3.Connection = Depends(get_db),
) -> NoteOut:
    now = utc_now()
    next_position = connection.execute(
        "SELECT COALESCE(MAX(position), -1) + 1 FROM notes"
    ).fetchone()[0]

    cursor = connection.execute(
        """
        INSERT INTO notes (title, body, position, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (payload.title, payload.body, next_position, now, now),
    )
    note_id = cursor.lastrowid
    assert note_id is not None

    try:
        if payload.tags:
            set_note_tags(connection, note_id, payload.tags)
    except TagError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return serialize_note(connection, note_or_404(connection, note_id))


@router.patch("/api/notes/{note_id}", response_model=NoteOut)
def update_note(
    note_id: int,
    payload: NoteUpdate,
    connection: sqlite3.Connection = Depends(get_db),
) -> NoteOut:
    note_or_404(connection, note_id)

    if payload.title is not None:
        if len(payload.title) > MAX_TITLE_LENGTH:
            raise HTTPException(status_code=400, detail="Title is too long.")
        connection.execute(
            "UPDATE notes SET title = ?, updated_at = ? WHERE id = ?",
            (payload.title, utc_now(), note_id),
        )

    if payload.body is not None:
        if len(payload.body) > MAX_BODY_LENGTH:
            raise HTTPException(status_code=400, detail="Body is too long.")
        connection.execute(
            "UPDATE notes SET body = ?, updated_at = ? WHERE id = ?",
            (payload.body, utc_now(), note_id),
        )

    if payload.tags is not None:
        try:
            set_note_tags(connection, note_id, payload.tags)
        except TagError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        touch_note(connection, note_id)

    return serialize_note(connection, note_or_404(connection, note_id))


@router.delete("/api/notes/{note_id}", status_code=204)
def delete_note(
    note_id: int,
    connection: sqlite3.Connection = Depends(get_db),
) -> Response:
    note_or_404(connection, note_id)
    connection.execute("DELETE FROM notes WHERE id = ?", (note_id,))
    return Response(status_code=204)


@router.post("/api/notes/{note_id}/tags", response_model=NoteOut)
def add_tag_to_note(
    note_id: int,
    payload: TagAttach,
    connection: sqlite3.Connection = Depends(get_db),
) -> NoteOut:
    note_or_404(connection, note_id)
    try:
        attach_tag_to_note(connection, note_id, payload.name)
    except TagError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    touch_note(connection, note_id)
    return serialize_note(connection, note_or_404(connection, note_id))


@router.delete("/api/notes/{note_id}/tags/{tag_id}", response_model=NoteOut)
def remove_tag_from_note(
    note_id: int,
    tag_id: int,
    connection: sqlite3.Connection = Depends(get_db),
) -> NoteOut:
    note_or_404(connection, note_id)
    removed = detach_tag_from_note(connection, note_id, tag_id)
    if not removed:
        raise HTTPException(status_code=404, detail="Tag is not on this note.")
    touch_note(connection, note_id)
    return serialize_note(connection, note_or_404(connection, note_id))
