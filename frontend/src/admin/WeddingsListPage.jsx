import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../lib/api'
import { daysUntil, formatDate, plural } from '../lib/format'
import AdminTopBar from './AdminTopBar'
import { useAuth } from './AuthContext'

/**
 * What the photographer has left, on the page where they'd reach for "adaugă
 * nuntă". Silent for the administrator, who never spends anything, and for a
 * healthy subscription with weeks still on it — a banner that's always there
 * stops being read.
 */
function BillingNotice({ billing }) {
  if (!billing || billing.status === 'superadmin') return null

  if (billing.status === 'subscription') {
    const left = daysUntil(billing.subscription_until)
    if (left === null || left > 14) return null
    return (
      <div className="mb-6 flex flex-wrap items-center gap-x-3 gap-y-1 rounded-md border border-gold/60 bg-gold/5 px-4 py-3 text-sm">
        <span>
          Abonamentul tău expiră {left === 0 ? 'astăzi' : `în ${plural(left, 'zi', 'zile')}`}, pe{' '}
          {formatDate(billing.subscription_until)}.
        </span>
        <Link to="/studio/plata" className="text-gold hover:underline">
          Prelungește-l →
        </Link>
      </div>
    )
  }

  if (billing.status === 'per_wedding') {
    if (billing.wedding_credits > 2) return null
    return (
      <div className="mb-6 flex flex-wrap items-center gap-x-3 gap-y-1 rounded-md border border-border bg-surface px-4 py-3 text-sm text-muted">
        <span>
          Mai ai{' '}
          <span className="text-ink">
            {plural(billing.wedding_credits, 'nuntă disponibilă', 'nunți disponibile')}
          </span>
          .
        </span>
        <Link to="/studio/plata" className="text-gold hover:underline">
          Vezi opțiunile de plată →
        </Link>
      </div>
    )
  }

  return (
    <div className="mb-6 flex flex-wrap items-center gap-x-3 gap-y-1 rounded-md border border-gold/60 bg-gold/5 px-4 py-3 text-sm">
      <span>
        Nu mai ai nicio nuntă disponibilă. Galeriile create rămân online și le poți edita, dar nu
        poți începe una nouă.
      </span>
      <Link to="/studio/plata" className="text-gold hover:underline">
        Activează accesul →
      </Link>
    </div>
  )
}

export default function WeddingsListPage() {
  const { user, refreshUser } = useAuth()
  const [weddings, setWeddings] = useState(null)
  const [error, setError] = useState('')

  const billing = user?.billing
  const canCreate = !billing || billing.can_create_wedding

  useEffect(() => {
    api
      .get('/api/admin/weddings/')
      .then(setWeddings)
      .catch((err) => setError(err.message))
    // The allowance may have moved since this tab was opened — a gallery
    // created elsewhere, or a subscription the administrator just granted.
    refreshUser()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return (
    <div className="min-h-screen bg-bg px-4 py-8 font-sans text-ink sm:px-8 md:px-14 md:py-11">
      <div className="mx-auto max-w-5xl">
        <AdminTopBar
          title="Nunți"
          actions={
            canCreate ? (
              <Link
                to="/studio/nunti/noua"
                className="rounded-md bg-ink px-5 py-3 text-sm text-on-ink hover:opacity-90"
              >
                + Adaugă nuntă nouă
              </Link>
            ) : (
              <Link
                to="/studio/plata"
                state={{ blocked: true }}
                className="rounded-md border border-gold px-5 py-3 text-sm text-gold hover:bg-gold/5"
              >
                Activează accesul ca să adaugi nunți
              </Link>
            )
          }
        />

        <BillingNotice billing={billing} />

        {error && <p className="text-sm text-danger">{error}</p>}
        {!weddings && !error && <p className="text-sm text-muted">Se încarcă...</p>}
        {weddings && weddings.length === 0 && (
          <p className="text-sm text-muted">Nicio nuntă creată încă.</p>
        )}

        <div className="flex flex-col gap-px overflow-hidden rounded-lg bg-border">
          {weddings?.map((w) => (
            <div key={w.id} className="flex items-center gap-5 bg-surface px-5 py-4">
              <Link to={`/studio/nunti/${w.id}`} className="shrink-0">
                <div
                  className="h-16 w-16 rounded-md bg-cover bg-center"
                  style={{ backgroundImage: w.cover_photo_url ? `url(${w.cover_photo_url})` : undefined, backgroundColor: 'var(--color-border)' }}
                />
              </Link>
              <div className="flex-1">
                <Link to={`/studio/nunti/${w.id}`} className="font-serif text-lg hover:text-gold">
                  {w.title}
                </Link>
                <p className="mt-0.5 text-[13px] text-muted">
                  Fotograf {w.photographer_name} · {formatDate(w.created_at)} · {w.photos_count} poze · {w.people_count} persoane
                </p>
              </div>
              <div className="flex items-center gap-4 text-[13.5px] whitespace-nowrap">
                <Link to={`/studio/nunti/${w.id}/persoane`} className="text-muted hover:text-ink">
                  Persoane
                </Link>
                <Link to={`/studio/nunti/${w.id}/foldere`} className="text-muted hover:text-ink">
                  Foldere
                </Link>
                <a href={`/nunta/${w.slug}`} target="_blank" rel="noreferrer" className="text-gold hover:underline">
                  Vezi pagina publică &nbsp;→
                </a>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
