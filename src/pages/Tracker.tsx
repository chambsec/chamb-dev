import { useState, useEffect, useRef } from 'react'
import { api } from '../lib/api'
import './Tracker.css'

type Platform = 'x' | 'linkedin' | 'blog'
type PlatformFilter = 'all' | Platform

interface PostEntry {
  postId: string
  platform: Platform
  title: string
  url?: string
  notes?: string
  postedAt: string
  createdAt: string
}

interface BacklogItem {
  itemId: string
  title: string
  platform: Platform | 'all'
  notes?: string
  sortOrder: number
  createdAt: string
  updatedAt?: string
}

interface LogForm {
  platform: Platform
  title: string
  url: string
  notes: string
  postedAt: string
}

const PLAT_LABEL: Record<Platform, string> = { x: 'X', linkedin: 'LinkedIn', blog: 'Blog' }

function today(): string {
  return new Date().toISOString().slice(0, 10)
}

function fmtDate(iso: string): string {
  return iso ? iso.slice(0, 10) : ''
}

const INIT_LOG: LogForm = { platform: 'x', title: '', url: '', notes: '', postedAt: today() }

export default function Tracker() {
  const [posts, setPosts] = useState<PostEntry[]>([])
  const [backlog, setBacklog] = useState<BacklogItem[]>([])
  const [filter, setFilter] = useState<PlatformFilter>('all')
  const [showLogForm, setShowLogForm] = useState(false)
  const [logForm, setLogForm] = useState<LogForm>(INIT_LOG)
  const [addTitle, setAddTitle] = useState('')
  const [addPlat, setAddPlat] = useState<Platform | 'all'>('all')
  const [isLoading, setIsLoading] = useState(true)
  const [logSaving, setLogSaving] = useState(false)
  const [dragOverId, setDragOverId] = useState<string | null>(null)
  const dragId = useRef<string | null>(null)

  useEffect(() => { void loadData() }, [])

  async function loadData() {
    setIsLoading(true)
    try {
      const [p, b] = await Promise.all([
        api<PostEntry[]>('GET', '/posts'),
        api<BacklogItem[]>('GET', '/backlog'),
      ])
      setPosts(p)
      setBacklog(b)
    } finally {
      setIsLoading(false)
    }
  }

  async function logPost() {
    if (!logForm.title.trim() || !logForm.postedAt) return
    setLogSaving(true)
    try {
      const post = await api<PostEntry>('POST', '/posts', logForm)
      setPosts(prev => [post, ...prev])
      setLogForm(INIT_LOG)
      setShowLogForm(false)
    } finally {
      setLogSaving(false)
    }
  }

  async function deletePost(postId: string) {
    await api<{ ok: boolean }>('DELETE', `/posts/${postId}`)
    setPosts(prev => prev.filter(p => p.postId !== postId))
  }

  async function addBacklogItem() {
    if (!addTitle.trim()) return
    const item = await api<BacklogItem>('POST', '/backlog', {
      title: addTitle.trim(),
      platform: addPlat,
      sortOrder: backlog.length,
    })
    setBacklog(prev => [...prev, item])
    setAddTitle('')
  }

  async function deleteBacklogItem(itemId: string) {
    await api<{ ok: boolean }>('DELETE', `/backlog/${itemId}`)
    setBacklog(prev => prev.filter(i => i.itemId !== itemId))
  }

  function onDragStart(id: string) { dragId.current = id }

  function onDragOver(e: React.DragEvent, id: string) {
    e.preventDefault()
    setDragOverId(id)
  }

  function onDragLeave() { setDragOverId(null) }

  function onDragEnd() { dragId.current = null; setDragOverId(null) }

  function onDrop(targetId: string) {
    const dragged = dragId.current
    if (!dragged || dragged === targetId) { dragId.current = null; setDragOverId(null); return }
    const sorted = [...backlog].sort((a, b) => a.sortOrder - b.sortOrder)
    const from = sorted.find(i => i.itemId === dragged)
    if (!from) { dragId.current = null; setDragOverId(null); return }
    const rest = sorted.filter(i => i.itemId !== dragged)
    const idx = rest.findIndex(i => i.itemId === targetId)
    rest.splice(idx, 0, from)
    const reordered = rest.map((item, i) => ({ ...item, sortOrder: i }))
    setBacklog(reordered)
    reordered.forEach(item => { void api('PUT', `/backlog/${item.itemId}`, item) })
    dragId.current = null
    setDragOverId(null)
  }

  const filteredPosts = filter === 'all' ? posts : posts.filter(p => p.platform === filter)

  const monthGroups: Record<string, Record<Platform, number>> = {}
  posts.forEach(p => {
    const m = p.postedAt.slice(0, 7)
    if (!monthGroups[m]) monthGroups[m] = { x: 0, linkedin: 0, blog: 0 }
    monthGroups[m][p.platform]++
  })
  const months = Object.keys(monthGroups).sort().reverse()

  if (isLoading) {
    return <div className="tracker-loading">Loading...</div>
  }

  return (
    <div className="tracker-page">

      {/* ── Post Log ─────────────────────────────────────────────────────── */}
      <section className="tracker-section">
        <div className="section-header">
          <div className="section-title-row">
            <span className="section-title">Post Log</span>
            <div className="filter-tabs">
              {(['all', 'x', 'linkedin', 'blog'] as const).map(f => (
                <button
                  key={f}
                  className={`filter-tab${filter === f ? ' filter-tab--on' : ''}`}
                  onClick={() => setFilter(f)}
                >
                  {f === 'all' ? 'All' : PLAT_LABEL[f]}
                </button>
              ))}
            </div>
          </div>
          <button className="action-btn" onClick={() => setShowLogForm(v => !v)}>
            {showLogForm ? 'Cancel' : '+ Log Post'}
          </button>
        </div>

        {showLogForm && (
          <div className="log-form">
            <div className="log-form-row">
              <div className="log-form-field">
                <span className="field-label">Platform</span>
                <div className="plat-btns">
                  {(['x', 'linkedin', 'blog'] as Platform[]).map(p => (
                    <button
                      key={p}
                      className={`plat-btn${logForm.platform === p ? ' plat-btn--on' : ''}`}
                      onClick={() => setLogForm(f => ({ ...f, platform: p }))}
                    >
                      {PLAT_LABEL[p]}
                    </button>
                  ))}
                </div>
              </div>
              <div className="log-form-field">
                <span className="field-label">Date</span>
                <input
                  type="date"
                  className="log-input"
                  value={logForm.postedAt}
                  onChange={e => setLogForm(f => ({ ...f, postedAt: e.target.value }))}
                />
              </div>
            </div>
            <div className="log-form-field" style={{ marginBottom: 8 }}>
              <span className="field-label">Title</span>
              <input
                className="log-input log-input--wide"
                type="text"
                placeholder="Post title or topic"
                value={logForm.title}
                onChange={e => setLogForm(f => ({ ...f, title: e.target.value }))}
              />
            </div>
            <div className="log-form-field" style={{ marginBottom: 8 }}>
              <span className="field-label">URL (optional)</span>
              <input
                className="log-input log-input--wide"
                type="text"
                placeholder="https://..."
                value={logForm.url}
                onChange={e => setLogForm(f => ({ ...f, url: e.target.value }))}
              />
            </div>
            <div className="log-form-actions">
              <button
                className="save-btn"
                onClick={() => void logPost()}
                disabled={logSaving || !logForm.title.trim()}
              >
                {logSaving ? 'Saving...' : 'Log Post'}
              </button>
            </div>
          </div>
        )}

        {filteredPosts.length === 0 ? (
          <div className="empty-state">
            {posts.length === 0 ? 'No posts logged yet. Hit + Log Post to start.' : 'No posts for this platform.'}
          </div>
        ) : (
          <table className="post-table">
            <thead>
              <tr>
                <th className="post-th">Date</th>
                <th className="post-th">Platform</th>
                <th className="post-th">Title</th>
                <th className="post-th post-th--url">URL</th>
                <th className="post-th post-th--del" />
              </tr>
            </thead>
            <tbody>
              {filteredPosts.map(post => (
                <tr key={post.postId} className="post-row">
                  <td className="post-td post-td--date">{fmtDate(post.postedAt)}</td>
                  <td className="post-td">
                    <span className={`plat-chip plat-chip--${post.platform}`}>
                      {PLAT_LABEL[post.platform]}
                    </span>
                  </td>
                  <td className="post-td post-td--title">{post.title}</td>
                  <td className="post-td post-td--url">
                    {post.url && /^https?:\/\//i.test(post.url) ? (
                      <a href={post.url} target="_blank" rel="noopener noreferrer" className="post-link">
                        ↗
                      </a>
                    ) : null}
                  </td>
                  <td className="post-td post-td--del">
                    <button className="del-btn" onClick={() => void deletePost(post.postId)}>×</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      {/* ── Writing Backlog ───────────────────────────────────────────────── */}
      <section className="tracker-section">
        <div className="section-header">
          <span className="section-title">Writing Backlog</span>
        </div>

        <div className="backlog-list">
          {backlog.length === 0 && (
            <div className="empty-state">Nothing in the backlog. Add ideas below.</div>
          )}
          {backlog.map(item => (
            <div
              key={item.itemId}
              className={`backlog-item${dragOverId === item.itemId ? ' backlog-item--dragover' : ''}`}
              draggable
              onDragStart={() => onDragStart(item.itemId)}
              onDragOver={e => onDragOver(e, item.itemId)}
              onDragLeave={onDragLeave}
              onDragEnd={onDragEnd}
              onDrop={() => onDrop(item.itemId)}
            >
              <span className="drag-handle">⠿</span>
              <span className={`plat-chip plat-chip--${item.platform}`}>
                {item.platform === 'all' ? 'Any' : PLAT_LABEL[item.platform as Platform]}
              </span>
              <span className="backlog-title">{item.title}</span>
              <button className="del-btn" onClick={() => void deleteBacklogItem(item.itemId)}>×</button>
            </div>
          ))}
        </div>

        <div className="add-backlog-row">
          <div className="plat-btns">
            {(['all', 'x', 'linkedin', 'blog'] as const).map(p => (
              <button
                key={p}
                className={`plat-btn${addPlat === p ? ' plat-btn--on' : ''}`}
                onClick={() => setAddPlat(p)}
              >
                {p === 'all' ? 'Any' : PLAT_LABEL[p]}
              </button>
            ))}
          </div>
          <input
            className="log-input"
            type="text"
            placeholder="Add idea to backlog..."
            value={addTitle}
            style={{ flex: 1 }}
            onChange={e => setAddTitle(e.target.value)}
            onKeyDown={e => { if (e.key === 'Enter') void addBacklogItem() }}
          />
          <button
            className="action-btn"
            onClick={() => void addBacklogItem()}
            disabled={!addTitle.trim()}
          >
            Add
          </button>
        </div>
      </section>

      {/* ── Monthly Cadence ───────────────────────────────────────────────── */}
      {months.length > 0 && (
        <section className="tracker-section">
          <div className="section-header">
            <span className="section-title">Monthly Cadence</span>
          </div>
          <table className="cadence-table">
            <thead>
              <tr>
                <th className="cadence-th">Month</th>
                <th className="cadence-th">X</th>
                <th className="cadence-th">LinkedIn</th>
                <th className="cadence-th">Blog</th>
                <th className="cadence-th">Total</th>
              </tr>
            </thead>
            <tbody>
              {months.map(m => {
                const g = monthGroups[m]
                const total = g.x + g.linkedin + g.blog
                const [yr, mo] = m.split('-')
                const label = new Date(Number(yr), Number(mo) - 1, 1)
                  .toLocaleString('en-US', { month: 'short', year: 'numeric' })
                return (
                  <tr key={m} className="cadence-row">
                    <td className="cadence-td cadence-td--month">{label}</td>
                    <td className="cadence-td">{g.x || '-'}</td>
                    <td className="cadence-td">{g.linkedin || '-'}</td>
                    <td className="cadence-td">{g.blog || '-'}</td>
                    <td className="cadence-td cadence-td--total">{total}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </section>
      )}

    </div>
  )
}
