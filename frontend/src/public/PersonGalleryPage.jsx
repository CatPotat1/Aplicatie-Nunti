import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, API_BASE } from '../lib/api'
import JustifiedGrid from './JustifiedGrid'
import Lightbox from './Lightbox'
import ShareModal from './ShareModal'

export default function PersonGalleryPage() {
  const { slug, personId } = useParams()
  const [wedding, setWedding] = useState(null)
  const [person, setPerson] = useState(null)
  const [photos, setPhotos] = useState(null)
  const [error, setError] = useState('')
  const [lightboxIndex, setLightboxIndex] = useState(null)
  const [sharing, setSharing] = useState(false)

  useEffect(() => {
    let cancelled = false
    api
      .get(`/api/public/weddings/${slug}/`)
      .then((data) => {
        if (cancelled) return
        setWedding(data.wedding)
        setPerson(data.people.find((p) => String(p.id) === String(personId)) || null)
      })
      .catch((err) => !cancelled && setError(err.message))

    api
      .get(`/api/public/weddings/${slug}/people/${personId}/photos/`)
      .then((data) => !cancelled && setPhotos(data))
      .catch((err) => !cancelled && setError(err.message))

    return () => {
      cancelled = true
    }
  }, [slug, personId])

  function navigateLightbox(delta) {
    setLightboxIndex((prev) => {
      if (prev === null) return prev
      const next = prev + delta
      if (next < 0 || next >= photos.length) return prev
      return next
    })
  }

  if (error) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-bg px-6 text-center font-sans text-ink">
        <p className="text-sm text-muted">Persoana nu a fost găsită.</p>
      </div>
    )
  }

  const zipUrl = `${API_BASE}/api/public/weddings/${slug}/people/${personId}/photos/zip/`

  return (
    <div className="min-h-screen bg-bg font-sans text-ink">
      <div className="sticky top-0 z-20 flex items-center justify-between gap-4 border-b border-border bg-surface px-5 py-4">
        <Link to={`/nunta/${slug}`} className="text-sm text-muted hover:text-ink">
          ← Înapoi la galerie
        </Link>
        <div className="flex items-center gap-4">
          <a href={zipUrl} download aria-label="Descarcă toate pozele" className="text-ink">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none">
              <path d="M12 4v11M12 15l-4-4M12 15l4-4" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" />
              <path d="M5 17v2a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-2" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
            </svg>
          </a>
          <button type="button" onClick={() => setSharing(true)} aria-label="Distribuie" className="text-ink">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none">
              <path
                d="M17 8a3 3 0 1 0-2.83-4H14a3 3 0 0 0 .16 2.1L8.9 9.09a3 3 0 1 0 0 5.82l5.25 3.09A3 3 0 1 0 17 16a2.98 2.98 0 0 0-2.16.92L9.6 13.83a3 3 0 0 0 0-3.66l5.24-3.09c.55.57 1.32.92 2.16.92Z"
                stroke="currentColor"
                strokeWidth="1.3"
              />
            </svg>
          </button>
        </div>
      </div>

      <div className="flex flex-col items-center gap-3 px-6 py-10 text-center">
        <div
          className="h-28 w-28 rounded-full bg-cover bg-center"
          style={{
            backgroundImage: person?.cover_image_url ? `url(${person.cover_image_url})` : undefined,
            backgroundColor: 'var(--color-border)',
          }}
        />
        {person?.name && <h1 className="font-serif text-3xl">{person.name}</h1>}
        <p className="text-[13px] text-muted">
          {photos === null
            ? 'Se încarcă...'
            : `${photos.length} ${photos.length === 1 ? 'poză' : 'poze'} cu această persoană`}
        </p>
        {wedding && <p className="text-[12.5px] text-muted">{wedding.title}</p>}
      </div>

      <JustifiedGrid photos={photos || []} onSelectPhoto={setLightboxIndex} />

      {lightboxIndex !== null && photos && (
        <Lightbox
          photos={photos}
          index={lightboxIndex}
          onClose={() => setLightboxIndex(null)}
          onNavigate={navigateLightbox}
          zipUrl={zipUrl}
        />
      )}

      {sharing && <ShareModal url={window.location.href} onClose={() => setSharing(false)} />}
    </div>
  )
}
