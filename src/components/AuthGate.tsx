// src/components/AuthGate.tsx
import { useEffect, useState, type ReactNode } from 'react'
import { getCurrentUser, signInWithRedirect } from 'aws-amplify/auth'
import { Hub } from 'aws-amplify/utils'

const RETURN_PATH_KEY = 'cc_auth_return'

type AuthState = 'loading' | 'authenticated' | 'unauthenticated'

function saveReturnPath() {
  const path = window.location.pathname
  // Only save deep links — not the root callback URL itself
  if (path !== '/command/' && path !== '/command') {
    sessionStorage.setItem(RETURN_PATH_KEY, path)
  }
}

function restoreReturnPath() {
  const saved = sessionStorage.getItem(RETURN_PATH_KEY)
  if (saved) {
    sessionStorage.removeItem(RETURN_PATH_KEY)
    if (window.location.pathname !== saved) {
      window.location.replace(saved)
    }
  }
}

export function AuthGate({ children }: { children: ReactNode }) {
  const [authState, setAuthState] = useState<AuthState>('loading')

  useEffect(() => {
    checkAuth()

    const unsubscribe = Hub.listen('auth', ({ payload }) => {
      if (payload.event === 'signedIn') {
        setAuthState('authenticated')
        restoreReturnPath()
      }
      if (payload.event === 'signedOut') setAuthState('unauthenticated')
    })

    return unsubscribe
  }, [])

  async function checkAuth() {
    // If there's an OAuth code (or error) in the URL, Amplify is mid-exchange.
    // Don't call getCurrentUser() yet — it will fail and trigger signInWithRedirect()
    // which overwrites the PKCE state and breaks the exchange. Stay in loading state
    // and wait for the Hub 'signedIn' event instead.
    const params = new URLSearchParams(window.location.search)
    if (params.has('code') || params.has('error')) {
      return
    }

    try {
      await getCurrentUser()
      setAuthState('authenticated')
    } catch {
      saveReturnPath()
      setAuthState('unauthenticated')
    }
  }

  if (authState === 'loading') {
    return (
      <div style={{
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        height: '100vh', fontFamily: 'var(--mono)', fontSize: '11px',
        color: 'var(--muted)',
      }}>
        Loading...
      </div>
    )
  }

  if (authState === 'unauthenticated') {
    signInWithRedirect()
    return null
  }

  return <>{children}</>
}
