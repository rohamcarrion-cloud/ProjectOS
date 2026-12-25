import { useEffect, useState, type FormEvent } from 'react'
import {
  addTagToNote,
  createNote,
  deleteNote,
  fetchNotes,
  fetchTags,
  removeTagFromNote,
  updateNote,
} from './api'
import type { Note, Tag } from './types'

function parseTagInput(value: string): string[] {
  return value
    .split(',')
    .map((part) => part.trim())
    .filter(Boolean)
}

export default function NotesPage() {
  const [items, setItems] = useState<Note[]>([])
  const [knownTags, setKnownTags] = useState<Tag[]>([])
  const [title, setTitle] = useState('')
  const [body, setBody] = useState('')
  const [newItemTags, setNewItemTags] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function reload() {
    const [payload, tags] = await Promise.all([fetchNotes(), fetchTags()])
    setItems(payload.items)
    setKnownTags(tags)
  }

  useEffect(() => {
    let cancelled = false
    Promise.all([fetchNotes(), fetchTags()])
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
          setError(err instanceof Error ? err.message : 'Could not load Notes.')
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
      setError('Write a title before adding the note.')
      return
    }
    await run(async () => {
      await createNote(nextTitle, body.trim(), parseTagInput(newItemTags))
      setTitle('')
      setBody('')
      setNewItemTags('')
    })
  }

  return (
    <>
      <header className="header">
        <p className="eyebrow">ProjectOS</p>
        <h1>Notes</h1>
        <p className="summary">
          {items.length === 0
            ? 'No notes yet.'
            : items.length === 1
              ? '1 note'
              : `${items.length} notes`}
        </p>
      </header>

      <form className="composer" onSubmit={onCreate}>
        <label className="field">
          <span>Title</span>
          <input
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            placeholder="What is this note about?"
            maxLength={200}
            disabled={busy}
            data-testid="new-note-title"
          />
        </label>
        <label className="field">
          <span>Body</span>
          <textarea
            value={body}
            onChange={(event) => setBody(event.target.value)}
            placeholder="Optional details"
            maxLength={20000}
            rows={5}
            disabled={busy}
            data-testid="new-note-body"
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
            data-testid="new-note-tags"
          />
        </label>
        <button type="submit" disabled={busy} data-testid="add-note">
          Add note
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

      {loading ? <p className="muted">Loading notes…</p> : null}

      {!loading && items.length === 0 ? (
        <p className="empty">Add the first note you want to keep.</p>
      ) : null}

      <ul className="item-list">
        {items.map((item) => (
          <NoteRow
            key={item.id}
            item={item}
            busy={busy}
            onSaveTitle={(nextTitle) =>
              run(() =>
                updateNote(item.id, { title: nextTitle }).then(() => undefined),
              )
            }
            onSaveBody={(nextBody) =>
              run(() =>
                updateNote(item.id, { body: nextBody }).then(() => undefined),
              )
            }
            onDelete={() => run(() => deleteNote(item.id).then(() => undefined))}
            onAddTag={(name) =>
              run(() => addTagToNote(item.id, name).then(() => undefined))
            }
            onRemoveTag={(tagId) =>
              run(() =>
                removeTagFromNote(item.id, tagId).then(() => undefined),
              )
            }
          />
        ))}
      </ul>
    </>
  )
}

type NoteRowProps = {
  item: Note
  busy: boolean
  onSaveTitle: (title: string) => void
  onSaveBody: (body: string) => void
  onDelete: () => void
  onAddTag: (name: string) => void
  onRemoveTag: (tagId: number) => void
}

function NoteRow({
  item,
  busy,
  onSaveTitle,
  onSaveBody,
  onDelete,
  onAddTag,
  onRemoveTag,
}: NoteRowProps) {
  const [editingTitle, setEditingTitle] = useState(false)
  const [editingBody, setEditingBody] = useState(false)
  const [titleDraft, setTitleDraft] = useState(item.title)
  const [bodyDraft, setBodyDraft] = useState(item.body)
  const [tagDraft, setTagDraft] = useState('')

  function startEditingTitle() {
    setTitleDraft(item.title)
    setEditingTitle(true)
  }

  function saveTitle() {
    const nextTitle = titleDraft.trim()
    setEditingTitle(false)
    if (!nextTitle || nextTitle === item.title) {
      setTitleDraft(item.title)
      return
    }
    onSaveTitle(nextTitle)
  }

  function startEditingBody() {
    setBodyDraft(item.body)
    setEditingBody(true)
  }

  function saveBody() {
    const nextBody = bodyDraft.trim()
    setEditingBody(false)
    if (nextBody === item.body) {
      setBodyDraft(item.body)
      return
    }
    onSaveBody(nextBody)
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
    <li className="item note" data-testid={`note-${item.id}`}>
      <div className="item-main note-main">
        {editingTitle ? (
          <input
            className="title-edit"
            value={titleDraft}
            onChange={(event) => setTitleDraft(event.target.value)}
            onBlur={saveTitle}
            onKeyDown={(event) => {
              if (event.key === 'Enter') {
                event.preventDefault()
                saveTitle()
              }
              if (event.key === 'Escape') {
                setTitleDraft(item.title)
                setEditingTitle(false)
              }
            }}
            autoFocus
            disabled={busy}
            data-testid={`edit-note-title-${item.id}`}
          />
        ) : (
          <button
            type="button"
            className="title"
            onClick={startEditingTitle}
            disabled={busy}
            data-testid={`note-title-${item.id}`}
          >
            {item.title}
          </button>
        )}
        <button
          type="button"
          className="danger"
          onClick={onDelete}
          disabled={busy}
          data-testid={`delete-note-${item.id}`}
        >
          Remove
        </button>
      </div>

      {editingBody ? (
        <textarea
          className="body-edit"
          value={bodyDraft}
          onChange={(event) => setBodyDraft(event.target.value)}
          onBlur={saveBody}
          onKeyDown={(event) => {
            if (event.key === 'Escape') {
              setBodyDraft(item.body)
              setEditingBody(false)
            }
          }}
          autoFocus
          disabled={busy}
          rows={5}
          maxLength={20000}
          data-testid={`edit-note-body-${item.id}`}
        />
      ) : (
        <button
          type="button"
          className={item.body ? 'note-body' : 'note-body empty-body'}
          onClick={startEditingBody}
          disabled={busy}
          data-testid={`note-body-${item.id}`}
        >
          {item.body || 'Add a body'}
        </button>
      )}

      <div className="tags">
        {item.tags.map((tag) => (
          <span className="tag" key={tag.id} data-testid={`note-tag-${item.id}-${tag.id}`}>
            {tag.name}
            <button
              type="button"
              onClick={() => onRemoveTag(tag.id)}
              disabled={busy}
              aria-label={`Remove tag ${tag.name}`}
              data-testid={`remove-note-tag-${item.id}-${tag.id}`}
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
            data-testid={`add-note-tag-${item.id}`}
          />
        </form>
      </div>
    </li>
  )
}
