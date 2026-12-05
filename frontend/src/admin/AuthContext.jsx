import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { api, ApiError } from '../lib/api'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api
      .get('/api/auth/me/')
      .then((data) => setUser(data))
      .catch(() => setUser(null))
      .finally(() => setLoading(false))
  }, [])

  // The account's billing state changes underneath the app — a gallery is
  // created and a credit is spent, or the administrator grants a subscription
  // in another tab — so pages that care re-read it instead of trusting the
  // copy fetched at login.
  const refreshUser = useCallback(async () => {
    try {
      const data = await api.get('/api/auth/me/')
      setUser(data)
      return data
    } catch {
      return null
    }
  }, [])

  // Merges a change we already know the server accepted (or are about to ask
  // it to accept) into the account in memory, instead of re-fetching /me for
  // one field.
  const updateUser = useCallback((patch) => {
    setUser((current) => (current ? { ...current, ...patch } : current))
  }, [])

  const login = useCallback(async (email, password) => {
    await api.ensureCsrf()
    const data = await api.post('/api/auth/login/', { email, password })
    setUser(data)
    return data
  }, [])

  const logout = useCallback(async () => {
    try {
      await api.post('/api/auth/logout/')
    } catch (err) {
      if (!(err instanceof ApiError)) throw err
    }
    setUser(null)
  }, [])

  return (
    <AuthContext.Provider value={{ user, loading, login, logout, refreshUser, updateUser }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  return ctx
}

export function RequireAuth({ children }) {
  const { user, loading } = useAuth()
  const location = useLocation()

  if (loading) {
    return <div className="flex min-h-screen items-center justify-center text-sm text-muted">Se încarcă...</div>
  }
  if (!user) {
    return <Navigate to="/studio/login" state={{ from: location }} replace />
  }
  return children
}
