// src/pages/Dashboard.tsx
import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../lib/api'
import './Dashboard.css'

interface ContentItem {
  contentId: string
  title: string
  status: 'Draft' | 'Scheduled' | 'Published'
  createdAt: string
  publishedAt?: string
  readTime: number
  slug?: string
}

function fmtDate(iso: string): string {
  const d = new Date(iso)
  const mo = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][d.getMonth()]
  return `${mo} ${d.getDate()}`
}

function fmtNum(n: number): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`
  if (n >= 1_000) return `${(n / 1_000).toFixed(1)}k`
  return String(n)
}

// Returns the Monday of the week containing d, as a ms timestamp
function weekStartMs(d: Date): number {
  const day = d.getDay() // 0=Sun … 6=Sat
  const diff = (day + 6) % 7  // days since Monday
  return new Date(d.getFullYear(), d.getMonth(), d.getDate() - diff).getTime()
}

function calcStreak(publishedDates: string[]): number {
  const weeks = new Set(publishedDates.map(iso => weekStartMs(new Date(iso))))
  let check = weekStartMs(new Date())
  // If current week has no post yet, start streak check from last week
  if (!weeks.has(check)) check -= 7 * 86_400_000
  let streak = 0
  while (weeks.has(check)) {
    streak++
    check -= 7 * 86_400_000
  }
  return streak
}

export default function Dashboard() {
  const [items, setItems] = useState<ContentItem[]>([])
  const [loading, setLoading] = useState(true)
  const [visits, setVisits] = useState<number | null>(null)
  const [visitsLoading, setVisitsLoading] = useState(true)
  const navigate = useNavigate()

  useEffect(() => {
    api<ContentItem[]>('GET', '/content')
      .then(setItems)
      .catch(console.error)
      .finally(() => setLoading(false))

    api<{ visits: number }>('GET', '/stats/visits')
      .then(r => setVisits(r.visits))
      .catch(() => setVisits(null))
      .finally(() => setVisitsLoading(false))
  }, [])

  const now = new Date()
  const monthStart = new Date(now.getFullYear(), now.getMonth(), 1)
  const published = items.filter(i => i.status === 'Published' && i.publishedAt)
  const publishedDates = published.map(i => i.publishedAt!)

  const postsThisMonth = published.filter(i => new Date(i.publishedAt!) >= monthStart).length
  const thisWeekMs = weekStartMs(now)
  const postsThisWeek = published.filter(i => weekStartMs(new Date(i.publishedAt!)) === thisWeekMs).length
  const streak = calcStreak(publishedDates)

  const monthLabel = now.toLocaleString('default', { month: 'short' }) + ' ' + now.getFullYear()

  const stats = [
    {
      label: 'posts this month',
      value: loading ? '...' : String(postsThisMonth),
      source: monthLabel,
      placeholder: loading,
    },
    {
      label: 'weekly visits',
      value: visitsLoading ? '...' : (visits === null ? '—' : fmtNum(visits)),
      source: 'cloudfront · last 7 days',
      placeholder: visitsLoading || visits === null,
    },
    {
      label: 'week streak',
      value: loading ? '...' : String(streak),
      source: loading ? '' : `${postsThisWeek} this wk · ${postsThisMonth} this mo`,
      placeholder: loading,
    },
  ]

  const recent = items
    .filter(i => i.status === 'Published')
    .sort((a, b) => (b.publishedAt ?? b.createdAt).localeCompare(a.publishedAt ?? a.createdAt))
    .slice(0, 5)

  const drafts = items
    .filter(i => i.status === 'Draft')
    .sort((a, b) => b.createdAt.localeCompare(a.createdAt))
    .slice(0, 5)

  return (
    <div className="dash">

      {/* ── Stats ─────────────────────────────────────────── */}
      <div className="dash-stats">
        {stats.map(s => (
          <div className="stat-card" key={s.label}>
            <span className="stat-label">{s.label}</span>
            <span className={`stat-value${s.placeholder ? ' stat-value--placeholder' : ''}`}>
              {s.value}
            </span>
            <span className="stat-source">{s.source}</span>
          </div>
        ))}
      </div>

      {/* ── Panels ────────────────────────────────────────── */}
      <div className="dash-panels">

        {/* Recent Posts */}
        <div className="dash-panel">
          <div className="panel-header">
            <span className="panel-title">Recent posts</span>
            <span className="panel-count">{loading ? '' : recent.length}</span>
          </div>
          <div className="panel-list">
            {loading && <div className="panel-loading">Loading...</div>}
            {!loading && recent.length === 0 && (
              <div className="panel-empty">No published posts yet.</div>
            )}
            {recent.map(item => (
              <a
                key={item.contentId}
                className="panel-item"
                href={item.slug ? `https://chamb.dev/writing/${item.slug}/` : '#'}
                target="_blank"
                rel="noopener noreferrer"
              >
                <span className="panel-item-title">{item.title || 'Untitled'}</span>
                <span className="panel-item-meta">
                  <span className="panel-item-date">{fmtDate(item.publishedAt ?? item.createdAt)}</span>
                  <span className="panel-item-rt">{item.readTime}m</span>
                  <span className="panel-item-arrow">↗</span>
                </span>
              </a>
            ))}
          </div>
        </div>

        {/* Ready to Publish */}
        <div className="dash-panel">
          <div className="panel-header">
            <span className="panel-title">Ready to publish</span>
            <span className="panel-count">{loading ? '' : drafts.length}</span>
          </div>
          <div className="panel-list">
            {loading && <div className="panel-loading">Loading...</div>}
            {!loading && drafts.length === 0 && (
              <div className="panel-empty">No drafts. Hit + in Content to start one.</div>
            )}
            {drafts.map(item => (
              <div
                key={item.contentId}
                className="panel-item"
                style={{ cursor: 'pointer' }}
                onClick={() => navigate('/content')}
              >
                <span className="panel-item-title">{item.title || 'Untitled'}</span>
                <span className="panel-item-meta">
                  <span className="panel-item-date">{fmtDate(item.createdAt)}</span>
                  <span className="panel-item-rt">{item.readTime}m</span>
                  <span className="panel-item-arrow">→</span>
                </span>
              </div>
            ))}
          </div>
        </div>

      </div>
    </div>
  )
}
