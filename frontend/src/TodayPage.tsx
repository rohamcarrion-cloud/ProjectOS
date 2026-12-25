import { useEffect, useState, type FormEvent } from 'react'
import {
  addTagToItem,
  createFocusItem,
  deleteFocusItem,
  fetchTags,
  fetchToday,
  removeTagFromItem,
  updateFocusItem,
} from './api'
import {
  formatDisplayDate,
  localToday,
  msUntilNextLocalMidnight,
} from './localDate'
import type { FocusItem, Tag } from './types'

function parseTagInput(value: string): string[] {
  return value
    .split(',')
    .map((part) => part.trim())
    .filter(Boolean)
}

export default function TodayPage() {
  const [focusDate, setFocusDate] = useState(localToday)
  const [items, setItems] = useState<FocusItem[]>([])
  const [knownTags, setKnownTags] = useState<Tag[]>([])
  const [title, setTitle] = useState('')
  const [newItemTags, setNewItemTags] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  function refreshFocusDate() {
    const today = localToday()
    setFocusDate((current) => (current === today ? current : today))
    return today
  }

  async function reload(date: string) {
    const [today, tags] = await Promise.all([fetchToday(date), fetchTags()])
    setItems(today.items)
    setKnownTags(tags)
  }

  useEffect(() => {
    const timeoutId = window.setTimeout(
      refreshFocusDate,
      msUntilNextLocalMidnight(),
    )
    window.addEventListener('focus', refreshFocusDate)
    document.addEventListener('visibilitychange', refreshFocusDate)
    return () => {
      window.clearTimeout(timeoutId)
      window.removeEventListener('focus', refreshFocusDate)
      document.removeEventListener('visibilitychange', refreshFocusDate)
    }
  }, [focusDate])

  useEffect(() => {
    let cancelled = false
    Promise.all([fetchToday(focusDate), fetchTags()])
      .then(([today, tags]) => {
        if (cancelled) {
          return
        }
        setItems(today.items)
        setKnownTags(tags)
        setError(null)
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Could not load Today.')
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false)
        }
      })
    return () => {
      cancelled = true
    }
  }, [focusDate])

  async function run(action: () => Promise<void>, date = focusDate) {
    setBusy(true)
    setError(null)
    try {
      await action()
      await reload(date)
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Something went wrong.')
    } finally {
      setBusy(false)
    }
  }

  async function onCreate(event: FormEvent) {
    event.preventDefault()
    const nextTitle = title.trim()
    if (!nextTitle) {
      setError('Write a focus item before adding it.')
      return
    }
    const today = refreshFocusDate()
    await run(async () => {
      await createFocusItem(today, nextTitle, parseTagInput(newItemTags))
      setTitle('')
      setNewItemTags('')
    }, today)
  }

  const openCount = items.filter((item) => !item.completed).length
  const doneCount = items.length - openCount

  return (
    <main className="page">
      <header className="header">
        <p className="eyebrow">ProjectOS</p>
        <h1>Today</h1>
        <p className="date">{formatDisplayDate(focusDate)}</p>
        <p className="summary">
          {items.length === 0
            ? 'No focus items yet.'
            : `${openCount} open · ${doneCount} done`}
        </p>
      </header>

      <form className="composer" onSubmit={onCreate}>
        <label className="field">
          <span>Focus item</span>
          <input
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            placeholder="What matters today?"
            maxLength={200}
            disabled={busy}
            data-testid="new-item-title"
          />
        </label>
        <label className="field">
          <span>Tags</span>
          <input
            value={newItemTags}
            onChange={(event) => setNewItemTags(event.target.value)}
            placeholder="Optional, comma-separated"
            list="known-tags"
            disabled={busy}
            data-testid="new-item-tags"
          />
        </label>
        <button type="submit" disabled={busy} data-testid="add-item">
          Add to today
        </button>
      </form>

      <datalist id="known-tags">
        {knownTags.map((tag) => (
          <option key={tag.id} value={tag.name} />
        ))}
      </datalist>

      {error ? (
        <p className="error" role="alert">
          {error}
        </p>
      ) : null}

      {loading ? <p className="muted">Loading today’s list…</p> : null}

      {!loading && items.length === 0 ? (
        <p className="empty">Add the first thing you want to finish today.</p>
      ) : null}

      <ul className="item-list">
        {items.map((item) => (
          <FocusItemRow
            key={item.id}
            item={item}
            busy={busy}
            onToggle={() =>
              run(() =>
                updateFocusItem(item.id, { completed: !item.completed }).then(
                  () => undefined,
                ),
              )
            }
            onRename={(nextTitle) =>
              run(() =>
                updateFocusItem(item.id, { title: nextTitle }).then(
                  () => undefined,
                ),
              )
            }
            onDelete={() =>
              run(() => deleteFocusItem(item.id).then(() => undefined))
            }
            onAddTag={(name) =>
              run(() => addTagToItem(item.id, name).then(() => undefined))
            }
            onRemoveTag={(tagId) =>
              run(() =>
                removeTagFromItem(item.id, tagId).then(() => undefined),
              )
            }
          />
        ))}
      </ul>
    </main>
  )
}

type FocusItemRowProps = {
  item: FocusItem
  busy: boolean
  onToggle: () => void
  onRename: (title: string) => void
  onDelete: () => void
  onAddTag: (name: string) => void
  onRemoveTag: (tagId: number) => void
}

function FocusItemRow({
  item,
  busy,
  onToggle,
  onRename,
  onDelete,
  onAddTag,
  onRemoveTag,
}: FocusItemRowProps) {
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState(item.title)
  const [tagDraft, setTagDraft] = useState('')

  function startEditing() {
    setDraft(item.title)
    setEditing(true)
  }

  function saveTitle() {
    const nextTitle = draft.trim()
    setEditing(false)
    if (!nextTitle || nextTitle === item.title) {
      setDraft(item.title)
      return
    }
    onRename(nextTitle)
  }

  function submitTag(event: FormEvent) {
    event.preventDefault()
    const name = tagDraft.trim()
    if (!name) {
      return
    }
    setTagDraft('')
    onAddTag(name)
  }

  return (
    <li className={item.completed ? 'item done' : 'item'} data-testid={`item-${item.id}`}>
      <div className="item-main">
        <input
          type="checkbox"
          checked={item.completed}
          onChange={onToggle}
          disabled={busy}
          aria-label={`Mark ${item.title} ${item.completed ? 'open' : 'done'}`}
          data-testid={`complete-${item.id}`}
        />
        {editing ? (
          <input
            className="title-edit"
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            onBlur={saveTitle}
            onKeyDown={(event) => {
              if (event.key === 'Enter') {
                event.preventDefault()
                saveTitle()
              }
              if (event.key === 'Escape') {
                setDraft(item.title)
                setEditing(false)
              }
            }}
            autoFocus
            disabled={busy}
            data-testid={`edit-title-${item.id}`}
          />
        ) : (
          <button
            type="button"
            className="title"
            onClick={startEditing}
            disabled={busy}
            data-testid={`title-${item.id}`}
          >
            {item.title}
          </button>
        )}
        <button
          type="button"
          className="danger"
          onClick={onDelete}
          disabled={busy}
          data-testid={`delete-${item.id}`}
        >
          Remove
        </button>
      </div>

      <div className="tags">
        {item.tags.map((tag) => (
          <span className="tag" key={tag.id} data-testid={`tag-${item.id}-${tag.id}`}>
            {tag.name}
            <button
              type="button"
              onClick={() => onRemoveTag(tag.id)}
              disabled={busy}
              aria-label={`Remove tag ${tag.name}`}
              data-testid={`remove-tag-${item.id}-${tag.id}`}
            >
              ×
            </button>
          </span>
        ))}
        <form className="tag-form" onSubmit={submitTag}>
          <input
            value={tagDraft}
            onChange={(event) => setTagDraft(event.target.value)}
            placeholder="Add tag"
            list="known-tags"
            disabled={busy}
            aria-label={`Add a tag to ${item.title}`}
            data-testid={`add-tag-${item.id}`}
          />
        </form>
      </div>
    </li>
  )
}
