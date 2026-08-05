import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../lib/api'
import AdminTopBar from './AdminTopBar'

function formatDate(iso) {
  if (!iso) return ''
  return new Date(iso).toLocaleDateString('ro-RO', { year: 'numeric', month: 'long', day: 'numeric' })
}

export default function WeddingsListPage() {
  const [weddings, setWeddings] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api
      .get('/api/admin/weddings/')
      .then(setWeddings)
      .catch((err) => setError(err.message))
  }, [])

  return (
    <div className="min-h-screen bg-bg px-8 py-11 font-sans text-ink md:px-14">
      <div className="mx-auto max-w-5xl">
        <AdminTopBar
          label="Panou admin"
          title="Nunți"
          actions={
            <Link
              to="/studio/nunti/noua"
              className="rounded-md bg-ink px-5 py-3 text-sm text-white hover:opacity-90"
            >
              + Adaugă nuntă nouă
            </Link>
          }
        />

        {error && <p className="text-sm text-red-700">{error}</p>}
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
