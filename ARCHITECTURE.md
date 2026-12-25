# Architecture

ProjectOS is a local-first personal command center. This document describes the slice that exists now: the **Today** home view, its daily focus list, the **Tasks** list, and tags.

Later modules (Notes, Links, Search) are not implemented. The folders and schema are shaped so those modules can be added without rewriting Today or Tasks.

## What runs where

```
Browser (React)
    |  HTTP JSON on localhost
    v
FastAPI
    |  SQL
    v
SQLite file  backend/data/projectos.db
```

Everything stays on the machine:

- The UI is a Vite React app at `http://127.0.0.1:5173`.
- The API is FastAPI at `http://127.0.0.1:8000`.
- Vite proxies `/api` to FastAPI during development, so the browser talks to one origin.
- SQLite is a single file. There is no account system and no remote service.

## Folders

```
backend/
  app/
    main.py          FastAPI app, CORS, startup
    db.py            SQLite connection and schema load
    schema.sql       tables that exist now
    tags.py          shared tag helpers
    schemas.py       request and response models
    routes/
      today.py       Today endpoints
      tasks.py       Tasks endpoints
  tests/             API and tag tests
  data/              SQLite file (created at runtime)

frontend/
  src/
    App.tsx          navigation and which page to show
    TodayPage.tsx    Today screen
    TasksPage.tsx    Tasks screen
    api.ts           fetch wrappers for the Today and Tasks APIs
    types.ts         TypeScript shapes matching the API
    localDate.ts     browser-local YYYY-MM-DD
```

When a later module is built, it should get its own route file under `backend/app/routes/`, its own tables in `schema.sql`, and its own page under `frontend/src/`. Shared tag helpers stay in `backend/app/tags.py`.

## Navigation

The React app has two pages. Today is the default. Tasks is at `#/tasks`. The hash is enough for this local app: there is no client-side router, and a reload of `#/tasks` opens Tasks again. Switching pages does not change the API; each page loads its own list.

## Data model

Five tables exist today.

**`focus_items`** is the daily focus list. Each row has a title, a calendar `focus_date` (`YYYY-MM-DD`), a completed flag, and a position on that day.

**`tasks`** is the standing task list. Each row has a title, a completed flag, and a position. A task is not tied to a calendar day.

**`tags`** is the shared tag vocabulary. Each row stores the display `name` and a Unicode casefolded `name_key`. Identity uses `name_key`, so `Project` and `project` are the same tag, and so are `École` and `école`. The first spelling that is stored is kept.

**`focus_item_tags`** links a focus item to tags. One item can have many tags, and one tag can sit on many items.

**`task_tags`** links a task to the same `tags` table. A tag created on Today can be reused on a task, and the other way around.

Later modules should add their own item tables and their own junction tables, for example `note_tags` and `link_tags`, all pointing at `tags`. Search can then look across those tables. Those tables are not created yet.

## How a Today action moves

### Load Today

1. The Today page reads the browser's local date and calls `GET /api/today?date=YYYY-MM-DD`. If the page stays open past midnight, it refreshes that date on the next local midnight, on window focus, and again when a new item is submitted.
2. FastAPI parses the date, reads `focus_items` for that day, and for each item reads its tags through `focus_item_tags`.
3. The JSON response is `{ date, items }`. Each item includes its tag list.
4. React renders the list. A reload repeats the same read, so the SQLite file is the source of truth.

The API also accepts a missing date and uses the server's local date. The UI always sends the browser date so "today" matches the person using the app.

### Create a focus item

1. The form posts `POST /api/today/items` with `{ title, date, tags }`.
2. FastAPI inserts a `focus_items` row for that date.
3. For each tag name, `tags.py` trims the name, then inserts with `ON CONFLICT(name_key) DO NOTHING` and reads the row back. Two requests that create the same new tag both reuse that one row.
4. The created item, including tags, is returned. The UI reloads Today from the API.

### Edit, complete, or remove

- Edit title or completed flag: `PATCH /api/today/items/{id}`.
- Replace the whole tag set in the same PATCH by sending `tags`.
- Remove: `DELETE /api/today/items/{id}`. SQLite `ON DELETE CASCADE` removes that item's `focus_item_tags` rows. Unused tag names stay in `tags` so they can be reused.

### Add or remove one tag

- Add: `POST /api/today/items/{id}/tags` with `{ name }`. Same get-or-create path as create.
- Remove: `DELETE /api/today/items/{id}/tags/{tag_id}`. This deletes the junction row only.

`GET /api/tags` returns the shared vocabulary. The Today form and the Tasks form both use it as tag suggestions. Search is not built; this endpoint is only the tag list.

## How a Tasks action moves

### Load Tasks

1. The Tasks page calls `GET /api/tasks` and `GET /api/tags`.
2. FastAPI reads every `tasks` row, ordered by position, and for each task reads its tags through `task_tags`.
3. The JSON response is `{ items }`. Each task includes its tag list.
4. React renders the list. A reload repeats the same read, so the SQLite file is the source of truth.

Tasks and Today lists stay separate. Creating a task does not add a focus item, and creating a focus item does not add a task.

### Create a task

1. The form posts `POST /api/tasks` with `{ title, tags }`.
2. FastAPI inserts a `tasks` row at the next position.
3. For each tag name, `tags.py` uses the same conflict-safe get-or-create path as Today, then inserts a `task_tags` row.
4. The created task, including tags, is returned. The UI reloads Tasks from the API.

### Edit, complete, or remove

- Edit title or completed flag: `PATCH /api/tasks/{id}`.
- Replace the whole tag set in the same PATCH by sending `tags`.
- Remove: `DELETE /api/tasks/{id}`. SQLite `ON DELETE CASCADE` removes that task's `task_tags` rows. Unused tag names stay in `tags` so they can be reused.

### Add or remove one tag

- Add: `POST /api/tasks/{id}/tags` with `{ name }`. Same get-or-create path as create.
- Remove: `DELETE /api/tasks/{id}/tags/{tag_id}`. This deletes the `task_tags` row only. The tag can still sit on a focus item.

## Request path inside the backend

1. `main.py` starts FastAPI and calls `init_db()`, which runs `schema.sql` if the tables are missing. An existing Today database picks up the new `tasks` and `task_tags` tables on the next start. `migrate_tag_keys()` also upgrades an older `tags` table to Unicode `name_key` identity, remapping both `focus_item_tags` and `task_tags` when duplicate spellings are merged.
2. Each request gets a SQLite connection from `get_db()`. Foreign keys are turned on, and WAL mode lets reads overlap. The connection commits if the handler succeeds and rolls back if it raises. Connections are opened with `check_same_thread=False` because FastAPI may open, use, and close a sync dependency on different worker threads. Each request still has its own connection.
3. `routes/today.py` and `routes/tasks.py` validate input with the models in `schemas.py`, then read or write SQLite.
4. Tag rules live in `tags.py`. Today writes `focus_item_tags`; Tasks writes `task_tags`. Both attach names from the shared `tags` table.

The database path is `backend/data/projectos.db`. Tests set `PROJECTOS_DB` to a temporary file so they do not touch the development database.

## What this slice does not do

- No Notes, Links, or Search UI or API
- No accounts, sync, or hosted services
- No automatic SQLite backups
- No JSON export or import

Those can be added later on top of the same SQLite file and the shared `tags` table.
