import { useEffect, useState, type FormEvent } from 'react'
import {
  addTagToTask,
  createTask,
  deleteTask,
  fetchTags,
  fetchTasks,
  removeTagFromTask,
  updateTask,
} from './api'
import type { Tag, Task } from './types'

function parseTagInput(value: string): string[] {
  return value
    .split(',')
    .map((part) => part.trim())
    .filter(Boolean)
}

export default function TasksPage() {
  const [items, setItems] = useState<Task[]>([])
  const [knownTags, setKnownTags] = useState<Tag[]>([])
  const [title, setTitle] = useState('')
  const [newItemTags, setNewItemTags] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function reload() {
    const [payload, tags] = await Promise.all([fetchTasks(), fetchTags()])
    setItems(payload.items)
    setKnownTags(tags)
  }

  useEffect(() => {
    let cancelled = false
    Promise.all([fetchTasks(), fetchTags()])
      .then(([payload, tags]) => {
        if (cancelled) {
          return
        }
        setItems(payload.items)
        setKnownTags(tags)
        setError(null)
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Could not load Tasks.')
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
  }, [])

  async function run(action: () => Promise<void>) {
    setBusy(true)
    setError(null)
    try {
      await action()
      await reload()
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
      setError('Write a task before adding it.')
      return
    }
    await run(async () => {
      await createTask(nextTitle, parseTagInput(newItemTags))
      setTitle('')
      setNewItemTags('')
    })
  }

  const openCount = items.filter((item) => !item.completed).length
  const doneCount = items.length - openCount

  return (
    <>
      <header className="header">
        <p className="eyebrow">ProjectOS</p>
        <h1>Tasks</h1>
        <p className="summary">
          {items.length === 0
            ? 'No tasks yet.'
            : `${openCount} open · ${doneCount} done`}
        </p>
      </header>

      <form className="composer" onSubmit={onCreate}>
        <label className="field">
          <span>Task</span>
          <input
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            placeholder="What needs doing?"
            maxLength={200}
            disabled={busy}
            data-testid="new-task-title"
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
            data-testid="new-task-tags"
          />
        </label>
        <button type="submit" disabled={busy} data-testid="add-task">
          Add task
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

      {loading ? <p className="muted">Loading tasks…</p> : null}

      {!loading && items.length === 0 ? (
        <p className="empty">Add the first task you want to keep track of.</p>
      ) : null}

      <ul className="item-list">
        {items.map((item) => (
          <TaskRow
            key={item.id}
            item={item}
            busy={busy}
            onToggle={() =>
              run(() =>
                updateTask(item.id, { completed: !item.completed }).then(
                  () => undefined,
                ),
              )
            }
            onRename={(nextTitle) =>
              run(() =>
                updateTask(item.id, { title: nextTitle }).then(() => undefined),
              )
            }
            onDelete={() => run(() => deleteTask(item.id).then(() => undefined))}
            onAddTag={(name) =>
              run(() => addTagToTask(item.id, name).then(() => undefined))
            }
            onRemoveTag={(tagId) =>
              run(() =>
                removeTagFromTask(item.id, tagId).then(() => undefined),
              )
            }
          />
        ))}
      </ul>
    </>
  )
}

type TaskRowProps = {
  item: Task
  busy: boolean
  onToggle: () => void
  onRename: (title: string) => void
  onDelete: () => void
  onAddTag: (name: string) => void
  onRemoveTag: (tagId: number) => void
}

function TaskRow({
  item,
  busy,
  onToggle,
  onRename,
  onDelete,
  onAddTag,
  onRemoveTag,
}: TaskRowProps) {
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
    <li className={item.completed ? 'item done' : 'item'} data-testid={`task-${item.id}`}>
      <div className="item-main">
        <input
          type="checkbox"
          checked={item.completed}
          onChange={onToggle}
          disabled={busy}
          aria-label={`Mark ${item.title} ${item.completed ? 'open' : 'done'}`}
          data-testid={`complete-task-${item.id}`}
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
            data-testid={`edit-task-title-${item.id}`}
          />
        ) : (
          <button
            type="button"
            className="title"
            onClick={startEditing}
            disabled={busy}
            data-testid={`task-title-${item.id}`}
          >
            {item.title}
          </button>
        )}
        <button
          type="button"
          className="danger"
          onClick={onDelete}
          disabled={busy}
          data-testid={`delete-task-${item.id}`}
        >
          Remove
        </button>
      </div>

      <div className="tags">
        {item.tags.map((tag) => (
          <span className="tag" key={tag.id} data-testid={`task-tag-${item.id}-${tag.id}`}>
            {tag.name}
            <button
              type="button"
              onClick={() => onRemoveTag(tag.id)}
              disabled={busy}
              aria-label={`Remove tag ${tag.name}`}
              data-testid={`remove-task-tag-${item.id}-${tag.id}`}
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
            data-testid={`add-task-tag-${item.id}`}
          />
        </form>
      </div>
    </li>
  )
}
