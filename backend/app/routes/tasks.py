"""Tasks: the standing task list and its tags."""

from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Response

from app.db import get_db
from app.schemas import TagAttach, TagOut, TaskCreate, TaskOut, TaskUpdate, TasksOut
from app.tags import (
    TagError,
    attach_tag_to_task,
    detach_tag_from_task,
    set_task_tags,
    tags_for_task,
    utc_now,
)

router = APIRouter()

MAX_TITLE_LENGTH = 200


def task_or_404(connection: sqlite3.Connection, task_id: int) -> sqlite3.Row:
    row = connection.execute(
        """
        SELECT id, title, completed, position, created_at, updated_at
        FROM tasks
        WHERE id = ?
        """,
        (task_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    return row


def serialize_task(connection: sqlite3.Connection, row: sqlite3.Row) -> TaskOut:
    return TaskOut(
        id=row["id"],
        title=row["title"],
        completed=bool(row["completed"]),
        position=row["position"],
        tags=[TagOut(**tag) for tag in tags_for_task(connection, row["id"])],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def touch_task(connection: sqlite3.Connection, task_id: int) -> None:
    connection.execute(
        "UPDATE tasks SET updated_at = ? WHERE id = ?",
        (utc_now(), task_id),
    )


@router.get("/api/tasks", response_model=TasksOut)
def get_tasks(connection: sqlite3.Connection = Depends(get_db)) -> TasksOut:
    rows = connection.execute(
        """
        SELECT id, title, completed, position, created_at, updated_at
        FROM tasks
        ORDER BY position, id
        """
    ).fetchall()
    return TasksOut(items=[serialize_task(connection, row) for row in rows])


@router.post("/api/tasks", response_model=TaskOut, status_code=201)
def create_task(
    payload: TaskCreate,
    connection: sqlite3.Connection = Depends(get_db),
) -> TaskOut:
    now = utc_now()
    next_position = connection.execute(
        "SELECT COALESCE(MAX(position), -1) + 1 FROM tasks"
    ).fetchone()[0]

    cursor = connection.execute(
        """
        INSERT INTO tasks (title, completed, position, created_at, updated_at)
        VALUES (?, 0, ?, ?, ?)
        """,
        (payload.title, next_position, now, now),
    )
    task_id = cursor.lastrowid
    assert task_id is not None

    try:
        if payload.tags:
            set_task_tags(connection, task_id, payload.tags)
    except TagError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return serialize_task(connection, task_or_404(connection, task_id))


@router.patch("/api/tasks/{task_id}", response_model=TaskOut)
def update_task(
    task_id: int,
    payload: TaskUpdate,
    connection: sqlite3.Connection = Depends(get_db),
) -> TaskOut:
    task_or_404(connection, task_id)

    if payload.title is not None:
        if len(payload.title) > MAX_TITLE_LENGTH:
            raise HTTPException(status_code=400, detail="Title is too long.")
        connection.execute(
            "UPDATE tasks SET title = ?, updated_at = ? WHERE id = ?",
            (payload.title, utc_now(), task_id),
        )

    if payload.completed is not None:
        connection.execute(
            "UPDATE tasks SET completed = ?, updated_at = ? WHERE id = ?",
            (1 if payload.completed else 0, utc_now(), task_id),
        )

    if payload.tags is not None:
        try:
            set_task_tags(connection, task_id, payload.tags)
        except TagError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        touch_task(connection, task_id)

    return serialize_task(connection, task_or_404(connection, task_id))


@router.delete("/api/tasks/{task_id}", status_code=204)
def delete_task(
    task_id: int,
    connection: sqlite3.Connection = Depends(get_db),
) -> Response:
    task_or_404(connection, task_id)
    connection.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    return Response(status_code=204)


@router.post("/api/tasks/{task_id}/tags", response_model=TaskOut)
def add_tag_to_task(
    task_id: int,
    payload: TagAttach,
    connection: sqlite3.Connection = Depends(get_db),
) -> TaskOut:
    task_or_404(connection, task_id)
    try:
        attach_tag_to_task(connection, task_id, payload.name)
    except TagError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    touch_task(connection, task_id)
    return serialize_task(connection, task_or_404(connection, task_id))


@router.delete("/api/tasks/{task_id}/tags/{tag_id}", response_model=TaskOut)
def remove_tag_from_task(
    task_id: int,
    tag_id: int,
    connection: sqlite3.Connection = Depends(get_db),
) -> TaskOut:
    task_or_404(connection, task_id)
    removed = detach_tag_from_task(connection, task_id, tag_id)
    if not removed:
        raise HTTPException(status_code=404, detail="Tag is not on this task.")
    touch_task(connection, task_id)
    return serialize_task(connection, task_or_404(connection, task_id))
