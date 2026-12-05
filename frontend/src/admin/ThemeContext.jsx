import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { api } from '../lib/api'
import { useAuth } from './AuthContext'

const ThemeContext = createContext(null)
const LIGHT = 'light'
const DARK = 'dark'
// Not the setting — the setting lives on the account. This only remembers what
// the last account on this browser was using, so a dark-theme photographer
// doesn't get a white flash on every cold load while /me is still in flight.
const HINT_KEY = 'studio-theme-hint'

function readHint() {
  try {
    return localStorage.getItem(HINT_KEY) === DARK ? DARK : LIGHT
  } catch {
    return LIGHT
  }
}

function writeHint(theme) {
  try {
    localStorage.setItem(HINT_KEY, theme)
  } catch {
    /* private mode, blocked site data — the hint is optional by design */
  }
}

/**
 * Light/dark for the studio panel, for photographers and administrator alike.
 *
 * The choice is stored **on the account** (`AdminUser.theme`), not in the
 * browser: it follows the photographer to whatever machine they edit on
 * tonight, and a shared computer doesn't hand one person's choice to the next.
 * Light is the default — the panel is designed on paper, dark is an opt-in.
 *
 * The attribute lands on <html> only while a /studio route is open. The public
 * gallery is a different product, with a palette the couple's guests see; it
 * isn't the photographer's to repaint from their own panel.
 */
export function ThemeProvider({ children }) {
  const { user, loading, updateUser } = useAuth()
  const { pathname } = useLocation()
  const [hint, setHint] = useState(readHint)

  // While the account is still loading there's nothing to read the theme from,
  // so the last-known one stands in — except on the login screen, which
  // belongs to no account and should just open light.
  const useHint = loading && pathname !== '/studio/login'
  const theme = useHint ? hint : user?.theme === DARK ? DARK : LIGHT

  const inStudio = pathname.startsWith('/studio')

  useEffect(() => {
    const root = document.documentElement
    if (inStudio && theme === DARK) root.setAttribute('data-theme', DARK)
    else root.removeAttribute('data-theme')
  }, [inStudio, theme])

  useEffect(() => {
    if (!loading && user) writeHint(user.theme === DARK ? DARK : LIGHT)
  }, [loading, user])

  const setTheme = useCallback(
    async (next) => {
      if (!user || next === theme) return
      // Applied first: flipping the whole panel a request later reads as lag.
      updateUser({ theme: next })
      setHint(next)
      writeHint(next)
      try {
        await api.post('/api/auth/theme/', { theme: next })
      } catch {
        updateUser({ theme })
        setHint(theme)
        writeHint(theme)
      }
    },
    [user, theme, updateUser],
  )

  const toggleTheme = useCallback(
    () => setTheme(theme === DARK ? LIGHT : DARK),
    [theme, setTheme],
  )

  return (
    <ThemeContext.Provider value={{ theme, setTheme, toggleTheme }}>
      {children}
    </ThemeContext.Provider>
  )
}

export function useTheme() {
  const ctx = useContext(ThemeContext)
  if (!ctx) throw new Error('useTheme must be used within ThemeProvider')
  return ctx
}

function SunIcon() {
  return (
    <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" aria-hidden="true">
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
    </svg>
  )
}

function MoonIcon() {
  return (
    <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M20 14.5A8.2 8.2 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z" />
    </svg>
  )
}

/** The switch itself, in the top bar of every panel page. */
export function ThemeToggle({ className = '' }) {
  const { theme, toggleTheme } = useTheme()
  const dark = theme === DARK
  const label = dark ? 'Treci pe tema deschisă' : 'Treci pe tema închisă'

  return (
    <button
      type="button"
      onClick={toggleTheme}
      title={label}
      aria-label={label}
      aria-pressed={dark}
      className={`flex h-8 w-8 items-center justify-center rounded-md border border-border text-muted hover:border-gold hover:text-ink ${className}`}
    >
      {dark ? <SunIcon /> : <MoonIcon />}
    </button>
  )
}
