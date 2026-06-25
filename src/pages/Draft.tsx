import { useState, useEffect, useRef, useCallback } from 'react'
import { fetchAuthSession } from 'aws-amplify/auth'
import './Draft.css'

type Platform = 'x' | 'linkedin' | 'blog'

const STORAGE_KEY = 'cc-draft-v1'
const DRAFT_ID_KEY = 'cc-draft-id-v1'
const API_URL = import.meta.env.VITE_API_URL as string

function loadLocal() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}')
  } catch {
    return {}
  }
}

async function getToken(): Promise<string> {
  const session = await fetchAuthSession()
  return session.tokens?.idToken?.toString() ?? ''
}

export default function Draft() {
  const saved = loadLocal()
  const [platform, setPlatform] = useState<Platform>(saved.platform ?? 'x')
  const [subject, setSubject] = useState<string>(saved.subject ?? '')
  const [body, setBody] = useState<string>(saved.body ?? '')
  const [output, setOutput] = useState<string>('')
  const [isGenerating, setIsGenerating] = useState(false)
  const [isFullscreen, setIsFullscreen] = useState(false)
  const [saveStatus, setSaveStatus] = useState<'saved' | 'saving'>('saved')
  const [genError, setGenError] = useState<string>('')
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const draftIdRef = useRef<string>(localStorage.getItem(DRAFT_ID_KEY) ?? '')

  const persistToDynamo = useCallback(async (data: { platform: string; subject: string; body: string }) => {
    try {
      const token = await getToken()
      const res = await fetch(`${API_URL}/draft`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
        body: JSON.stringify({ ...data, draftId: draftIdRef.current || undefined }),
      })
      if (res.ok) {
        const json = await res.json() as { draftId: string }
        if (!draftIdRef.current) {
          draftIdRef.current = json.draftId
          localStorage.setItem(DRAFT_ID_KEY, json.draftId)
        }
      }
    } catch {
      // fire-and-forget backup — silently swallow
    }
  }, [])

  const autoSave = useCallback((p: Platform, s: string, b: string) => {
    if (debounceRef.current) clearTimeout(debounceRef.current)
    setSaveStatus('saving')
    debounceRef.current = setTimeout(() => {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ platform: p, subject: s, body: b }))
      setSaveStatus('saved')
      void persistToDynamo({ platform: p, subject: s, body: b })
    }, 800)
  }, [persistToDynamo])

  useEffect(() => {
    autoSave(platform, subject, body)
  }, [platform, subject, body, autoSave])

  const wordCount = body.trim() ? body.trim().split(/\s+/).length : 0

  async function generate() {
    if (!body.trim()) return
    setIsGenerating(true)
    setGenError('')
    try {
      const token = await getToken()
      const res = await fetch(`${API_URL}/draft/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
        body: JSON.stringify({ platform, subject, body }),
      })
      const data = await res.json() as { text?: string; error?: string }
      if (!res.ok) throw new Error(data.error ?? 'Generation failed')
      setOutput(data.text ?? '')
    } catch (e) {
      setGenError(e instanceof Error ? e.message : 'Generation failed')
    } finally {
      setIsGenerating(false)
    }
  }

  function clearDraft() {
    setSubject('')
    setBody('')
    setOutput('')
    setGenError('')
    draftIdRef.current = ''
    localStorage.removeItem(STORAGE_KEY)
    localStorage.removeItem(DRAFT_ID_KEY)
  }

  async function copyOutput() {
    if (output) await navigator.clipboard.writeText(output)
  }

  const platformLabels: Record<Platform, string> = { x: 'X Thread', linkedin: 'LinkedIn', blog: 'Blog Post' }

  return (
    <div className={`draft-page${isFullscreen ? ' draft-page--fs' : ''}`}>
      <div className="compose-wrap">

        {/* Title bar */}
        <div className="compose-bar">
          <span className="compose-bar__label">New Draft</span>
          <div className="compose-bar__actions">
            <button className="compose-icon-btn" onClick={() => setIsFullscreen(f => !f)} title={isFullscreen ? 'Collapse' : 'Expand'}>
              {isFullscreen ? '⊡' : '⊞'}
            </button>
            <button className="compose-icon-btn" onClick={clearDraft} title="Clear draft">✕</button>
          </div>
        </div>

        {/* Platform selector (To field) */}
        <div className="compose-field">
          <span className="compose-field__label">To</span>
          <div className="platform-row">
            {(['x', 'linkedin', 'blog'] as Platform[]).map(p => (
              <button
                key={p}
                className={`platform-btn${platform === p ? ' platform-btn--on' : ''}`}
                onClick={() => setPlatform(p)}
              >
                {platformLabels[p]}
              </button>
            ))}
          </div>
        </div>

        {/* Subject */}
        <div className="compose-field">
          <span className="compose-field__label">Subject</span>
          <input
            className="compose-input"
            type="text"
            placeholder="What's the angle?"
            value={subject}
            onChange={e => setSubject(e.target.value)}
          />
        </div>

        {/* Body textarea */}
        <textarea
          className="compose-textarea"
          placeholder="Drop your raw notes, bullet points, or rough thinking here…"
          value={body}
          onChange={e => setBody(e.target.value)}
        />

        {/* Toolbar */}
        <div className="compose-toolbar">
          <button
            className="compose-generate-btn"
            onClick={() => void generate()}
            disabled={isGenerating || !body.trim()}
          >
            {isGenerating ? 'Generating…' : 'Generate →'}
          </button>
          <div className="compose-meta">
            <span className="compose-wordcount">{wordCount} words</span>
            <span className={`autosave-dot${saveStatus === 'saved' ? ' autosave-dot--green' : ''}`} />
            <span className="autosave-label">{saveStatus === 'saving' ? 'Saving…' : 'Saved'}</span>
          </div>
        </div>

        {/* Error */}
        {genError && <div className="compose-error">{genError}</div>}

        {/* Generated output */}
        {output && (
          <div className="compose-output">
            <div className="output-bar">
              <span className="output-tag">Generated</span>
              <div className="output-actions">
                <button className="output-btn" onClick={() => void copyOutput()}>Copy</button>
                <button className="output-btn" onClick={() => void generate()}>Regenerate</button>
              </div>
            </div>
            <pre className="output-text">{output}</pre>
          </div>
        )}

      </div>
    </div>
  )
}
