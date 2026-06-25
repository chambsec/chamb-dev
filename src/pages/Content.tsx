import { useState, useEffect, useRef } from 'react'
import { api } from '../lib/api'
import './Content.css'

type ContentStatus = 'Draft' | 'Scheduled' | 'Published'
type StatusFilter = 'all' | ContentStatus

interface ContentItem {
  contentId: string
  title: string
  body: string
  tags: string[]
  readTime: number
  scheduledAt?: string
  publishedAt?: string
  slug?: string
  status: ContentStatus
  createdAt: string
  updatedAt: string
}

interface EditForm {
  title: string
  body: string
  tagsRaw: string
  schedDate: string
  schedTime: string
  status: ContentStatus
}

function calcReadTime(text: string): number {
  const words = text.trim().split(/\s+/).filter(Boolean).length
  return Math.max(1, Math.ceil(words / 200))
}

function toIso(date: string, time: string): string {
  if (!date) return ''
  return new Date(`${date}T${time || '09:00'}:00`).toISOString()
}

function fromIso(iso?: string): { date: string; time: string } {
  if (!iso) return { date: '', time: '' }
  const d = new Date(iso)
  const pad = (n: number) => String(n).padStart(2, '0')
  return {
    date: `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`,
    time: `${pad(d.getHours())}:${pad(d.getMinutes())}`,
  }
}

const EMPTY_FORM: EditForm = {
  title: '',
  body: '',
  tagsRaw: '',
  schedDate: '',
  schedTime: '',
  status: 'Draft',
}

function itemToForm(item: ContentItem): EditForm {
  const { date, time } = fromIso(item.scheduledAt)
  return {
    title: item.title,
    body: item.body,
    tagsRaw: (item.tags ?? []).join(', '),
    schedDate: date,
    schedTime: time,
    status: item.status,
  }
}

export default function Content() {
  const [items, setItems] = useState<ContentItem[]>([])
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('all')
  const [selected, setSelected] = useState<ContentItem | null>(null)
  const [isNew, setIsNew] = useState(false)
  const [form, setForm] = useState<EditForm>(EMPTY_FORM)
  const [isSaving, setIsSaving] = useState(false)
  const [isLoading, setIsLoading] = useState(true)
  const [publishingId, setPublishingId] = useState<string | null>(null)
  const [confirmingDeleteId, setConfirmingDeleteId] = useState<string | null>(null)
  const pollRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  useEffect(() => {
    void loadItems()
    return () => { if (pollRef.current) clearTimeout(pollRef.current) }
  }, [])

  async function loadItems() {
    setIsLoading(true)
    try {
      const data = await api<ContentItem[]>('GET', '/content')
      setItems(data)
    } finally {
      setIsLoading(false)
    }
  }

  function selectItem(item: ContentItem) {
    setConfirmingDeleteId(null)
    setSelected(item)
    setIsNew(false)
    setForm(itemToForm(item))
  }

  function openNew() {
    setSelected(null)
    setIsNew(true)
    setForm(EMPTY_FORM)
    setConfirmingDeleteId(null)
  }

  function closeEditor() {
    setSelected(null)
    setIsNew(false)
  }

  function pollPublished(contentId: string) {
    const start = Date.now()
    const tick = async () => {
      if (Date.now() - start > 90_000) {
        setPublishingId(null)
        return
      }
      try {
        const data = await api<ContentItem[]>('GET', '/content')
        const item = data.find(i => i.contentId === contentId)
        if (item?.publishedAt) {
          setItems(data)
          setPublishingId(null)
          return
        }
      } catch (_) { /* keep polling */ }
      pollRef.current = setTimeout(tick, 2000)
    }
    pollRef.current = setTimeout(tick, 2000)
  }

  async function save() {
    if (!form.title.trim()) return
    setIsSaving(true)
    try {
      const tags = form.tagsRaw.split(',').map(t => t.trim()).filter(Boolean)
      const scheduledAt = toIso(form.schedDate, form.schedTime) || undefined
      const payload = {
        title: form.title.trim(),
        body: form.body,
        tags,
        readTime: calcReadTime(form.body),
        scheduledAt,
        status: form.status,
      }

      if (isNew) {
        const created = await api<ContentItem>('POST', '/content', payload)
        setItems(prev => [created, ...prev])
        if (form.status === 'Published') {
          setIsNew(false)
          setSelected(null)
          setPublishingId(created.contentId)
          api('POST', `/content/${created.contentId}/publish`, {}).catch(console.error)
          pollPublished(created.contentId)
        } else {
          setSelected(created)
          setIsNew(false)
          setForm(itemToForm(created))
        }
      } else if (selected) {
        const { contentId, status: prevStatus, createdAt } = selected
        const updated = await api<ContentItem>('PUT', `/content/${contentId}`, {
          ...payload,
          contentId,
          createdAt,
        })
        setItems(prev => prev.map(i => i.contentId === updated.contentId ? updated : i))

        if (form.status === 'Published') {
          setSelected(null)
          setIsNew(false)
          if (prevStatus !== 'Published') {
            // First-time publish of an existing draft/scheduled article
            setPublishingId(contentId)
            api('POST', `/content/${contentId}/publish`, {}).catch(console.error)
            pollPublished(contentId)
          } else {
            // Republish — overwrite HTML, fire and forget
            api('POST', `/content/${contentId}/publish`, { republish: true }).catch(console.error)
          }
        } else {
          setSelected(updated)
          setForm(itemToForm(updated))
        }
      }
    } finally {
      setIsSaving(false)
    }
  }

  async function deleteItem(contentId: string) {
    setConfirmingDeleteId(null)
    await api<{ ok: boolean }>('DELETE', `/content/${contentId}`)
    setItems(prev => prev.filter(i => i.contentId !== contentId))
    if (selected?.contentId === contentId) closeEditor()
  }

  const filtered = statusFilter === 'all' ? items : items.filter(i => i.status === statusFilter)
  const hasEditor = isNew || selected !== null

  const isExistingPublished = !isNew && selected?.status === 'Published'
  const willPublish = form.status === 'Published'
  let btnLabel: string
  if (isSaving) {
    btnLabel = willPublish
      ? (isExistingPublished ? 'Republishing...' : 'Publishing...')
      : 'Saving...'
  } else if (isNew) {
    btnLabel = willPublish ? 'Publish' : 'Create'
  } else {
    btnLabel = willPublish
      ? (isExistingPublished ? 'Republish' : 'Publish')
      : 'Save'
  }

  return (
    <div className="content-page">

      {/* ── Left panel: queue ─────────────────────────────────────────────── */}
      <div className="content-list-panel">
        <div className="list-header">
          <div className="status-filter-tabs">
            {(['all', 'Draft', 'Scheduled', 'Published'] as const).map(s => (
              <button
                key={s}
                className={`status-tab${statusFilter === s ? ' status-tab--on' : ''}`}
                onClick={() => setStatusFilter(s)}
              >
                {s === 'all' ? 'All' : s}
              </button>
            ))}
          </div>
          <button className="list-new-btn" onClick={openNew} title="New article">+</button>
        </div>

        <div className="content-list">
          {isLoading && <div className="list-empty">Loading...</div>}
          {!isLoading && filtered.length === 0 && (
            <div className="list-empty">
              {items.length === 0 ? 'Hit + to create your first article.' : 'Nothing with this status.'}
            </div>
          )}
          {filtered.map(item => {
            const isPublishing = publishingId === item.contentId
            const isConfirming = confirmingDeleteId === item.contentId
            return (
              <div
                key={item.contentId}
                className={[
                  'content-list-item',
                  selected?.contentId === item.contentId && !isNew ? 'content-list-item--on' : '',
                ].filter(Boolean).join(' ')}
                onClick={() => selectItem(item)}
              >
                <div className="list-item-top">
                  {isConfirming ? (
                    <div className="list-del-confirm">
                      <button
                        className="del-confirm-yes"
                        onClick={e => { e.stopPropagation(); void deleteItem(item.contentId) }}
                      >
                        delete
                      </button>
                      <button
                        className="del-confirm-no"
                        onClick={e => { e.stopPropagation(); setConfirmingDeleteId(null) }}
                      >
                        cancel
                      </button>
                    </div>
                  ) : (
                    <>
                      <span className={`status-chip status-chip--${isPublishing ? 'publishing' : item.status.toLowerCase()}`}>
                        {isPublishing ? 'Publishing...' : item.status}
                      </span>
                      <button
                        className="list-del-btn"
                        onClick={e => { e.stopPropagation(); setConfirmingDeleteId(item.contentId) }}
                      >
                        ×
                      </button>
                    </>
                  )}
                </div>
                <div className="list-item-title">{item.title || 'Untitled'}</div>
                <div className="list-item-meta">
                  {item.status === 'Published' && item.slug ? (
                    <a
                      className="list-item-url"
                      href={`https://chamb.dev/writing/${item.slug}/`}
                      target="_blank"
                      rel="noopener noreferrer"
                      onClick={e => e.stopPropagation()}
                    >
                      chamb.dev/writing/{item.slug}/
                    </a>
                  ) : item.scheduledAt ? (
                    <span>{fromIso(item.scheduledAt).date}</span>
                  ) : null}
                  <span>{item.readTime ?? 1} min</span>
                </div>
              </div>
            )
          })}
        </div>
      </div>

      {/* ── Right panel: editor ───────────────────────────────────────────── */}
      <div className="content-editor-panel">
        {!hasEditor ? (
          <div className="editor-empty">
            <span className="editor-empty-text">Select an article or hit + to create</span>
          </div>
        ) : (
          <div className="editor-wrap">
            {selected?.status === 'Published' && selected.slug && (
              <div className="editor-live-bar">
                <span className="editor-live-dot" />
                <span className="editor-live-label">live at</span>
                <a
                  className="editor-live-link"
                  href={`https://chamb.dev/writing/${selected.slug}/`}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  chamb.dev/writing/{selected.slug}/
                </a>
              </div>
            )}
            <input
              className="editor-title"
              type="text"
              placeholder="Title"
              value={form.title}
              onChange={e => setForm(f => ({ ...f, title: e.target.value }))}
            />
            <textarea
              className="editor-body"
              placeholder="Write here..."
              value={form.body}
              onChange={e => setForm(f => ({ ...f, body: e.target.value }))}
            />
            <div className="editor-meta-strip">
              <div className="meta-field">
                <span className="meta-label">Tags</span>
                <input
                  className="meta-input"
                  type="text"
                  placeholder="aws, opa, compliance"
                  value={form.tagsRaw}
                  onChange={e => setForm(f => ({ ...f, tagsRaw: e.target.value }))}
                />
              </div>
              <div className="meta-field meta-field--ro">
                <span className="meta-label">Read time</span>
                <span className="meta-value">{calcReadTime(form.body)} min</span>
              </div>
              <div className="meta-field">
                <span className="meta-label">Schedule</span>
                <div className="schedule-inputs">
                  <input
                    className="meta-input meta-input--date"
                    type="date"
                    value={form.schedDate}
                    onChange={e => setForm(f => ({ ...f, schedDate: e.target.value }))}
                  />
                  <input
                    className="meta-input meta-input--time"
                    type="time"
                    value={form.schedTime}
                    onChange={e => setForm(f => ({ ...f, schedTime: e.target.value }))}
                  />
                </div>
              </div>
              <div className="meta-field">
                <span className="meta-label">Status</span>
                <select
                  className="meta-select"
                  value={form.status}
                  onChange={e => setForm(f => ({ ...f, status: e.target.value as ContentStatus }))}
                >
                  <option value="Draft">Draft</option>
                  <option value="Scheduled">Schedule</option>
                  <option value="Published">Publish</option>
                </select>
              </div>
            </div>
            <div className="editor-actions">
              <button
                className="editor-save-btn"
                onClick={() => void save()}
                disabled={isSaving || !form.title.trim()}
              >
                {btnLabel}
              </button>
              <button className="editor-cancel-btn" onClick={closeEditor}>
                Cancel
              </button>
            </div>
          </div>
        )}
      </div>

    </div>
  )
}
