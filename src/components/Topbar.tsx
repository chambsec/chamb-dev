// src/components/Topbar.tsx
import './Topbar.css'
import { useTheme } from '../hooks/useTheme'

export function Topbar() {
  const [, toggleTheme] = useTheme()

  return (
    <header className="topbar">
      <a className="topbar-logo" href="/command/">
        cc<span className="dot">.</span>chamb<span className="dot">.</span>dev
      </a>
      <div className="topbar-right">
        <button
          className="theme-btn"
          onClick={toggleTheme}
          title="Toggle theme"
          aria-label="Toggle light/dark theme"
        >
          <svg width="12" height="12" viewBox="0 0 12 12" fill="none" aria-hidden="true">
            <circle cx="6" cy="6" r="2.5" fill="currentColor"/>
            <line x1="6" y1="0.5" x2="6" y2="2" stroke="currentColor" strokeWidth="1"/>
            <line x1="6" y1="10" x2="6" y2="11.5" stroke="currentColor" strokeWidth="1"/>
            <line x1="0.5" y1="6" x2="2" y2="6" stroke="currentColor" strokeWidth="1"/>
            <line x1="10" y1="6" x2="11.5" y2="6" stroke="currentColor" strokeWidth="1"/>
            <line x1="2.05" y1="2.05" x2="3.1" y2="3.1" stroke="currentColor" strokeWidth="1"/>
            <line x1="8.9" y1="8.9" x2="9.95" y2="9.95" stroke="currentColor" strokeWidth="1"/>
            <line x1="9.95" y1="2.05" x2="8.9" y2="3.1" stroke="currentColor" strokeWidth="1"/>
            <line x1="3.1" y1="8.9" x2="2.05" y2="9.95" stroke="currentColor" strokeWidth="1"/>
          </svg>
        </button>
        <div className="topbar-avatar" role="img" aria-label="Chris Chambers">CC</div>
      </div>
    </header>
  )
}
