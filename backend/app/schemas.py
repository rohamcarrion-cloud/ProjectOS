"""Request and response shapes for the Today, Tasks, and Notes APIs."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


class TagOut(BaseModel):
    id: int
    name: str


class FocusItemOut(BaseModel):
    id: int
    title: str
    focus_date: str
    completed: bool
    position: int
    tags: list[TagOut]
    created_at: str
    updated_at: str


class TodayOut(BaseModel):
    date: str
    items: list[FocusItemOut]


class FocusItemCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    date: str | None = None
    tags: list[str] = Field(default_factory=list)

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str) -> str:
        title = value.strip()
        if not title:
            raise ValueError("Title cannot be empty.")
        return title


class FocusItemUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    completed: bool | None = None
    tags: list[str] | None = None

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str | None) -> str | None:
        if value is None:
            return value
        title = value.strip()
        if not title:
            raise ValueError("Title cannot be empty.")
        return title


class TagAttach(BaseModel):
    name: str = Field(min_length=1, max_length=40)


class TaskOut(BaseModel):
    id: int
    title: str
    completed: bool
    position: int
    tags: list[TagOut]
    created_at: str
    updated_at: str


class TasksOut(BaseModel):
    items: list[TaskOut]


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    tags: list[str] = Field(default_factory=list)

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str) -> str:
        title = value.strip()
        if not title:
            raise ValueError("Title cannot be empty.")
        return title


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    completed: bool | None = None
    tags: list[str] | None = None

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str | None) -> str | None:
        if value is None:
            return value
        title = value.strip()
        if not title:
            raise ValueError("Title cannot be empty.")
        return title


class NoteOut(BaseModel):
    id: int
    title: str
    body: str
    position: int
    tags: list[TagOut]
    created_at: str
    updated_at: str


class NotesOut(BaseModel):
    items: list[NoteOut]


class NoteCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(default="", max_length=20000)
    tags: list[str] = Field(default_factory=list)

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str) -> str:
        title = value.strip()
        if not title:
            raise ValueError("Title cannot be empty.")
        return title

    @field_validator("body")
    @classmethod
    def body_keeps_inner_newlines(cls, value: str) -> str:
        return value.strip()


class NoteUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    body: str | None = Field(default=None, max_length=20000)
    tags: list[str] | None = None

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str | None) -> str | None:
        if value is None:
            return value
        title = value.strip()
        if not title:
            raise ValueError("Title cannot be empty.")
        return title

    @field_validator("body")
    @classmethod
    def body_keeps_inner_newlines(cls, value: str | None) -> str | None:
        if value is None:
            return value
        return value.strip()
