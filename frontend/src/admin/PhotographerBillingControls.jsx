import { useState } from 'react'
import { api } from '../lib/api'
import { daysUntil, formatDate, plural } from '../lib/format'

/**
 * One photographer's access to creating galleries, as the administrator sets
 * it: a count of paid galleries, or a subscription end date.
 *
 * The quick buttons (+1 nuntă, +1/6/12 luni) are what gets used after a
 * payment lands; the two fields underneath are there for corrections, which is
 * why they set an exact value instead of adding to one.
 */
export default function PhotographerBillingControls({ account, onUpdated }) {
  const billing = account.billing
  const [credits, setCredits] = useState(String(billing.wedding_credits))
  const [until, setUntil] = useState(billing.subscription_until || '')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function send(body) {
    setBusy(true)
    setError('')
    try {
      const updated = await api.post(`/api/auth/photographers/${account.id}/billing/`, body)
      setCredits(String(updated.billing.wedding_credits))
      setUntil(updated.billing.subscription_until || '')
      onUpdated(updated)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const left = daysUntil(billing.subscription_until)

  return (
    <div className="mt-4 grid grid-cols-1 gap-px overflow-hidden rounded-md bg-border md:grid-cols-2">
      <section className="bg-bg p-5">
        <h3 className="text-sm text-ink">Plată per nuntă</h3>
        <p className="mt-1 text-[12.5px] text-muted">
          Fiecare nuntă pe care o creează scade una. Nu se dau înapoi dacă galeria e ștearsă.
        </p>

        <div className="mt-4 flex flex-wrap items-center gap-2">
          {[1, 3, 5].map((n) => (
            <button
              key={n}
              type="button"
              disabled={busy}
              onClick={() => send({ add_credits: n })}
              className="rounded-md bg-ink px-3.5 py-2 text-[13px] text-on-ink hover:opacity-90 disabled:opacity-50"
            >
              + {n} {n === 1 ? 'nuntă' : 'nunți'}
            </button>
          ))}
          <button
            type="button"
            disabled={busy || billing.wedding_credits === 0}
            onClick={() => send({ add_credits: -1 })}
            className="rounded-md border border-border px-3.5 py-2 text-[13px] text-muted hover:text-ink disabled:opacity-40"
          >
            − 1
          </button>
        </div>

        <div className="mt-4 flex flex-wrap items-end gap-2">
          <label className="flex flex-col gap-1.5">
            <span className="text-[12px] text-muted">Nunți disponibile acum</span>
            <input
              type="number"
              min="0"
              value={credits}
              onChange={(e) => setCredits(e.target.value)}
              className="w-28 rounded-md border border-border bg-surface px-3 py-2 text-sm outline-none focus:border-gold"
            />
          </label>
          <button
            type="button"
            disabled={busy || credits === '' || Number(credits) === billing.wedding_credits}
            onClick={() => send({ wedding_credits: Number(credits) })}
            className="rounded-md border border-border px-4 py-2 text-[13px] text-muted hover:text-ink disabled:opacity-40"
          >
            Salvează
          </button>
        </div>
      </section>

      <section className="bg-bg p-5">
        <h3 className="text-sm text-ink">Abonament</h3>
        <p className="mt-1 text-[12.5px] text-muted">
          {billing.subscription_active
            ? `Activ până la ${formatDate(billing.subscription_until)} — ${plural(left, 'zi rămasă', 'zile rămase')}. Nunți nelimitate.`
            : billing.subscription_until
              ? `A expirat la ${formatDate(billing.subscription_until)}.`
              : 'Fără abonament. Cât e activ, poate crea nunți nelimitate.'}
        </p>

        <div className="mt-4 flex flex-wrap items-center gap-2">
          {[1, 6, 12].map((m) => (
            <button
              key={m}
              type="button"
              disabled={busy}
              onClick={() => send({ add_months: m })}
              className="rounded-md bg-ink px-3.5 py-2 text-[13px] text-on-ink hover:opacity-90 disabled:opacity-50"
            >
              + {m} {m === 1 ? 'lună' : 'luni'}
            </button>
          ))}
        </div>
        <p className="mt-2 text-[12px] text-muted">
          Prelungirea pornește de la data de expirare, dacă abonamentul e încă activ.
        </p>

        <div className="mt-4 flex flex-wrap items-end gap-2">
          <label className="flex flex-col gap-1.5">
            <span className="text-[12px] text-muted">Activ până la</span>
            <input
              type="date"
              value={until}
              onChange={(e) => setUntil(e.target.value)}
              className="rounded-md border border-border bg-surface px-3 py-2 text-sm outline-none focus:border-gold"
            />
          </label>
          <button
            type="button"
            disabled={busy || until === (billing.subscription_until || '')}
            onClick={() => send({ subscription_until: until || null })}
            className="rounded-md border border-border px-4 py-2 text-[13px] text-muted hover:text-ink disabled:opacity-40"
          >
            Salvează
          </button>
          {billing.subscription_until && (
            <button
              type="button"
              disabled={busy}
              onClick={() => send({ subscription_until: null })}
              className="rounded-md border border-border px-4 py-2 text-[13px] text-danger hover:bg-danger/5 disabled:opacity-40"
            >
              Oprește abonamentul
            </button>
          )}
        </div>
      </section>

      {error && <p className="bg-bg px-5 pb-4 text-sm text-danger md:col-span-2">{error}</p>}
    </div>
  )
}
