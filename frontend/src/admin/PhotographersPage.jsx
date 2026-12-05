import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { formatDate, plural } from '../lib/format'
import AdminTopBar from './AdminTopBar'
import { useAuth } from './AuthContext'
import PhotographerBillingControls from './PhotographerBillingControls'

const emptyForm = { email: '', full_name: '', password: '' }

/** One line saying whether this account may start a gallery, and on what. */
function billingSummary(billing) {
  if (!billing) return null
  if (billing.status === 'superadmin') {
    return { text: 'Administrator · acces nelimitat', warn: false }
  }
  if (billing.status === 'subscription') {
    return { text: `Abonament până la ${formatDate(billing.subscription_until)}`, warn: false }
  }
  if (billing.status === 'per_wedding') {
    return {
      text: plural(billing.wedding_credits, 'nuntă disponibilă', 'nunți disponibile'),
      warn: false,
    }
  }
  return {
    text: billing.subscription_until
      ? `Abonament expirat la ${formatDate(billing.subscription_until)} · nu poate crea nunți`
      : 'Fără plată · nu poate crea nunți',
    warn: true,
  }
}

export default function PhotographersPage() {
  const { user } = useAuth()
  const [accounts, setAccounts] = useState(null)
  const [form, setForm] = useState(emptyForm)
  const [creating, setCreating] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [openBilling, setOpenBilling] = useState(null)

  useEffect(() => {
    load()
  }, [])

  function load() {
    api
      .get('/api/auth/photographers/')
      .then(setAccounts)
      .catch((err) => setError(err.message))
  }

  async function handleCreate(e) {
    e.preventDefault()
    setError('')
    setSaving(true)
    try {
      const created = await api.post('/api/auth/photographers/', form)
      setAccounts((prev) => [...(prev || []), created])
      setForm(emptyForm)
      setCreating(false)
      // A new account starts with nothing paid for, so open its access panel
      // straight away rather than leaving the owner to wonder why the
      // photographer can't create anything.
      setOpenBilling(created.id)
      setNotice(`Contul ${created.email} a fost creat. Dă-i acces mai jos.`)
      setTimeout(() => setNotice(''), 4000)
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  async function handleDelete(account) {
    const warning = account.weddings_count
      ? `Ștergi contul ${account.email}? Cele ${account.weddings_count} galerii ale lui rămân, dar trec în grija ta.`
      : `Ștergi contul ${account.email}?`
    if (!confirm(warning)) return

    setError('')
    try {
      await api.del(`/api/auth/photographers/${account.id}/`)
      setAccounts((prev) => prev.filter((a) => a.id !== account.id))
    } catch (err) {
      setError(err.message)
    }
  }

  function handleAccountUpdated(updated) {
    setAccounts((prev) => prev.map((a) => (a.id === updated.id ? updated : a)))
  }

  async function handleResetPassword(account) {
    const newPassword = prompt(`Parolă nouă pentru ${account.email}:`)
    if (!newPassword) return
    setError('')
    try {
      await api.post(`/api/auth/photographers/${account.id}/password/`, {
        new_password: newPassword,
      })
      setNotice(`Parola pentru ${account.email} a fost schimbată.`)
      setTimeout(() => setNotice(''), 4000)
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div className="min-h-screen bg-bg px-4 py-8 font-sans text-ink sm:px-8 md:px-14 md:py-11">
      <div className="mx-auto max-w-4xl">
        <AdminTopBar
          title="Fotografi"
          actions={
            <button
              type="button"
              onClick={() => setCreating(true)}
              className="rounded-md bg-ink px-5 py-3 text-sm text-on-ink hover:opacity-90"
            >
              + Cont nou de fotograf
            </button>
          }
        />

        {error && <p className="mb-4 text-sm text-danger">{error}</p>}
        {notice && <p className="mb-4 text-sm text-gold">{notice}</p>}

        {creating && (
          <form
            onSubmit={handleCreate}
            className="mb-8 grid grid-cols-1 gap-4 rounded-lg border border-border bg-surface p-5 sm:grid-cols-3"
          >
            <label className="flex flex-col gap-2">
              <span className="text-xs text-muted">Email</span>
              <input
                type="email"
                required
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                className="rounded-md border border-border px-3 py-2 text-sm outline-none focus:border-gold"
              />
            </label>
            <label className="flex flex-col gap-2">
              <span className="text-xs text-muted">Nume (opțional)</span>
              <input
                value={form.full_name}
                onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                className="rounded-md border border-border px-3 py-2 text-sm outline-none focus:border-gold"
              />
            </label>
            <label className="flex flex-col gap-2">
              <span className="text-xs text-muted">Parolă inițială</span>
              <input
                type="text"
                required
                value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
                className="rounded-md border border-border px-3 py-2 text-sm outline-none focus:border-gold"
              />
            </label>
            <div className="flex gap-3 sm:col-span-3">
              <button
                type="submit"
                disabled={saving}
                className="rounded-md bg-ink px-5 py-2.5 text-sm text-on-ink disabled:opacity-60"
              >
                {saving ? 'Se creează...' : 'Creează contul'}
              </button>
              <button
                type="button"
                onClick={() => {
                  setCreating(false)
                  setForm(emptyForm)
                  setError('')
                }}
                className="rounded-md border border-border px-5 py-2.5 text-sm text-muted"
              >
                Anulează
              </button>
            </div>
            <p className="text-[12.5px] text-muted sm:col-span-3">
              Fotograful se conectează la aceeași adresă ca tine și vede doar galeriile lui.
              Dă-i parola inițială — și-o poate schimba din „Contul meu”.
            </p>
          </form>
        )}

        {!accounts && !error && <p className="text-sm text-muted">Se încarcă...</p>}

        <div className="flex flex-col gap-px overflow-hidden rounded-lg bg-border">
          {accounts?.map((account) => {
            const summary = billingSummary(account.billing)
            const isPhotographer = account.role !== 'superadmin'
            const open = openBilling === account.id
            return (
              <div key={account.id} className="bg-surface px-5 py-4">
                <div className="flex flex-wrap items-center gap-4">
                  <div className="min-w-0 flex-1">
                    <div className="text-sm text-ink">
                      {account.full_name || account.email}
                      {account.id === user?.id && (
                        <span className="ml-2 text-[12px] text-muted">(tu)</span>
                      )}
                    </div>
                    <div className="mt-0.5 text-[12.5px] text-muted">
                      {account.full_name ? `${account.email} · ` : ''}
                      {account.role === 'superadmin' ? 'Administrator' : 'Fotograf'} ·{' '}
                      {account.weddings_count} {account.weddings_count === 1 ? 'galerie' : 'galerii'}
                    </div>
                    {summary && (
                      <div
                        className={`mt-1 text-[12.5px] ${summary.warn ? 'text-danger' : 'text-gold'}`}
                      >
                        {summary.text}
                      </div>
                    )}
                  </div>
                  <div className="flex items-center gap-4 text-[13px]">
                    {isPhotographer && (
                      <button
                        type="button"
                        onClick={() => setOpenBilling(open ? null : account.id)}
                        className="text-muted hover:text-ink"
                      >
                        {open ? 'Ascunde accesul' : 'Acces și plată'}
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => handleResetPassword(account)}
                      className="text-muted hover:text-ink"
                    >
                      Resetează parola
                    </button>
                    {account.id !== user?.id && (
                      <button
                        type="button"
                        onClick={() => handleDelete(account)}
                        className="text-danger hover:underline"
                      >
                        Șterge
                      </button>
                    )}
                  </div>
                </div>

                {isPhotographer && open && (
                  <PhotographerBillingControls
                    account={account}
                    onUpdated={handleAccountUpdated}
                  />
                )}
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
