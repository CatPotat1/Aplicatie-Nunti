import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from './AuthContext'

export default function LoginPage() {
  const { login, user } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    if (user) {
      navigate(location.state?.from?.pathname || '/studio/nunti', { replace: true })
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user])

  if (user) return null

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      await login(email, password)
      navigate(location.state?.from?.pathname || '/studio/nunti', { replace: true })
    } catch (err) {
      setError(err.message || 'Autentificare eșuată.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-bg px-6 font-sans text-ink">
      <div className="w-full max-w-sm">
        <p className="mb-1 text-center text-xs tracking-[0.14em] text-muted uppercase">Panou admin</p>
        <h1 className="mb-8 text-center font-serif text-3xl font-medium">Autentificare</h1>

        <form onSubmit={handleSubmit} className="flex flex-col gap-5">
          <label className="flex flex-col gap-2">
            <span className="text-xs text-muted">Email</span>
            <input
              type="email"
              required
              autoFocus
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="rounded-md border border-border bg-surface px-3.5 py-3 text-sm text-ink outline-none focus:border-gold"
            />
          </label>
          <label className="flex flex-col gap-2">
            <span className="text-xs text-muted">Parolă</span>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="rounded-md border border-border bg-surface px-3.5 py-3 text-sm text-ink outline-none focus:border-gold"
            />
          </label>

          {error && <p className="text-sm text-red-700">{error}</p>}

          <button
            type="submit"
            disabled={submitting}
            className="mt-2 rounded-md bg-ink py-3 text-sm text-white transition-opacity disabled:opacity-60"
          >
            {submitting ? 'Se autentifică...' : 'Intră în cont'}
          </button>
        </form>
      </div>
    </div>
  )
}
