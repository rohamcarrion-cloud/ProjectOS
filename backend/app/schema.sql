-- ProjectOS schema for the current slice (Today).
--
-- Later modules should add their own tables (tasks, notes, links) and
-- their own junction tables that point at the shared `tags` table.
-- Search can then query across those tables. Do not add those tables yet.

PRAGMA foreign_keys = ON;

-- Shared vocabulary. Today uses this now; Tasks, Notes, and Links can reuse it.
-- `name` is the spelling shown in the UI. `name_key` is the Unicode casefolded
-- form used for identity, so École and école are the same tag.
CREATE TABLE IF NOT EXISTS tags (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    name_key TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL
);

-- Daily focus list. One row is one item on one calendar day.
CREATE TABLE IF NOT EXISTS focus_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    focus_date TEXT NOT NULL,
    completed INTEGER NOT NULL DEFAULT 0 CHECK (completed IN (0, 1)),
    position INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_focus_items_date
    ON focus_items (focus_date, position, id);

-- Junction for this slice. Later modules get their own tables,
-- for example task_tags, note_tags, and link_tags.
CREATE TABLE IF NOT EXISTS focus_item_tags (
    focus_item_id INTEGER NOT NULL,
    tag_id INTEGER NOT NULL,
    PRIMARY KEY (focus_item_id, tag_id),
    FOREIGN KEY (focus_item_id) REFERENCES focus_items (id) ON DELETE CASCADE,
    FOREIGN KEY (tag_id) REFERENCES tags (id) ON DELETE CASCADE
);
