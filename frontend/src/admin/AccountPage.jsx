import { useState } from 'react'
import { api } from '../lib/api'
import AdminTopBar from './AdminTopBar'
import { useAuth } from './AuthContext'

export default function AccountPage() {
  const { user } = useAuth()
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [confirm, setConfirm] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [saving, setSaving] = useState(false)

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')
    setNotice('')

    if (next !== confirm) {
      setError('Parolele noi nu coincid.')
      return
    }

    setSaving(true)
    try {
      await api.post('/api/auth/password/', { current_password: current, new_password: next })
      setCurrent('')
      setNext('')
      setConfirm('')
      setNotice('Parola a fost schimbată.')
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  const field = 'rounded-md border border-border bg-surface px-3.5 py-3 text-sm outline-none focus:border-gold'

  return (
    <div className="min-h-screen bg-bg px-4 py-8 font-sans text-ink sm:px-8 md:px-14 md:py-11">
      {/* Same container as the rest of the panel: at max-w-md the top bar had
          nowhere to put the title and the account links side by side, so both
          wrapped and this one page ended up looking unlike every other. The
          form keeps its own narrow width underneath instead. */}
      <div className="mx-auto max-w-4xl">
        <AdminTopBar label="Contul meu" title="Schimbă parola" />

        <div className="max-w-md">
        <p className="mb-6 text-[13px] text-muted">
          Ești conectat ca <span className="text-ink">{user?.email}</span> (
          {user?.role === 'superadmin' ? 'administrator' : 'fotograf'}).
        </p>

        {error && <p className="mb-4 text-sm text-danger">{error}</p>}
        {notice && <p className="mb-4 text-sm text-gold">{notice}</p>}

        <form onSubmit={handleSubmit} className="flex flex-col gap-5">
          <label className="flex flex-col gap-2">
            <span className="text-xs text-muted">Parola actuală</span>
            <input
              type="password"
              required
              value={current}
              onChange={(e) => setCurrent(e.target.value)}
              className={field}
            />
          </label>
          <label className="flex flex-col gap-2">
            <span className="text-xs text-muted">Parola nouă</span>
            <input
              type="password"
              required
              value={next}
              onChange={(e) => setNext(e.target.value)}
              className={field}
            />
          </label>
          <label className="flex flex-col gap-2">
            <span className="text-xs text-muted">Confirmă parola nouă</span>
            <input
              type="password"
              required
              value={confirm}
              onChange={(e) => setConfirm(e.target.value)}
              className={field}
            />
          </label>

          <button
            type="submit"
            disabled={saving}
            className="mt-2 rounded-md bg-ink py-3 text-sm text-on-ink disabled:opacity-60"
          >
            {saving ? 'Se salvează...' : 'Schimbă parola'}
          </button>
        </form>
        </div>
      </div>
    </div>
  )
}
