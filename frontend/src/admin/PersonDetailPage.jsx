import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api } from '../lib/api'
import AdminTopBar from './AdminTopBar'
import WeddingSubNav from './WeddingSubNav'

export default function PersonDetailPage() {
  const { id, personId } = useParams()
  const [wedding, setWedding] = useState(null)
  const [person, setPerson] = useState(null)
  const [photos, setPhotos] = useState([])
  const [name, setName] = useState('')
  const [savedMsg, setSavedMsg] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    api.get(`/api/admin/weddings/${id}/`).then(setWedding).catch((err) => setError(err.message))
    api
      .get(`/api/admin/people/${personId}/`)
      .then((data) => {
        setPerson(data)
        setName(data.name || '')
      })
      .catch((err) => setError(err.message))
    loadPhotos()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, personId])

  function loadPhotos() {
    api
      .get(`/api/admin/people/${personId}/photos/`)
      .then(setPhotos)
      .catch((err) => setError(err.message))
  }

  async function patchPerson(payload) {
    setError('')
    try {
      const updated = await api.patch(`/api/admin/people/${personId}/`, payload)
      setPerson(updated)
      return updated
    } catch (err) {
      setError(err.message)
    }
  }

  async function handleSaveName(e) {
    e.preventDefault()
    await patchPerson({ name: name.trim() })
    setSavedMsg('Salvat.')
    setTimeout(() => setSavedMsg(''), 2000)
  }

  async function handleRemovePhoto(photoId) {
    setPhotos((prev) => prev.filter((p) => p.id !== photoId))
    try {
      await api.patch(`/api/admin/people/${personId}/photos/`, { remove: [photoId] })
    } catch (err) {
      setError(err.message)
      loadPhotos()
    }
  }

  const hidden =
    person &&
    (person.visibility === 'hidden' || (person.visibility === 'auto' && person.auto_hidden))

  return (
    <div className="min-h-screen bg-bg px-4 py-8 font-sans text-ink sm:px-8 md:px-14 md:py-11">
      <div className="mx-auto max-w-5xl">
        <AdminTopBar
          label={`Persoane · ${wedding?.title || ''}`}
          title={person?.name || 'Persoană'}
          actions={
            <Link to={`/studio/nunti/${id}/persoane`} className="text-sm text-muted hover:text-ink">
              ← Toate persoanele
            </Link>
          }
        />
        {wedding && <WeddingSubNav weddingId={id} slug={wedding.slug} />}

        {error && <p className="mb-4 text-sm text-danger">{error}</p>}

        {person && (
          <div className="mb-9 flex flex-wrap items-center gap-6">
            <div
              className="h-28 w-28 shrink-0 rounded-full bg-cover bg-center"
              style={{
                backgroundImage: person.cover_image_url ? `url(${person.cover_image_url})` : undefined,
                backgroundColor: 'var(--color-border)',
              }}
            />

            <div className="flex flex-col gap-3">
              <form onSubmit={handleSaveName} className="flex items-center gap-2">
                <input
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Nume (opțional) — ex. Mireasa"
                  className="w-64 rounded-md border border-border bg-surface px-3 py-2 text-sm outline-none focus:border-gold"
                />
                <button type="submit" className="rounded-md bg-ink px-4 py-2 text-xs text-on-ink">
                  Salvează
                </button>
                {savedMsg && <span className="text-xs text-gold">{savedMsg}</span>}
              </form>

              <div className="flex flex-wrap items-center gap-4 text-[13px] text-muted">
                <span>{person.photos_count} poze</span>
                <span>calitate {Math.round((person.quality_score || 0) * 100)}%</span>
                <button
                  type="button"
                  onClick={() => patchPerson({ visibility: hidden ? 'shown' : 'hidden' })}
                  className="text-gold hover:underline"
                >
                  {hidden ? 'Afișează în galeria publică' : 'Ascunde din galeria publică'}
                </button>
                {person.representative_locked && (
                  <button
                    type="button"
                    onClick={() => patchPerson({ representative_locked: false })}
                    className="text-gold hover:underline"
                  >
                    Revino la poza aleasă automat
                  </button>
                )}
              </div>

              {person.auto_hidden && person.visibility === 'auto' && (
                <p className="max-w-md text-[12.5px] text-muted">
                  Ascunsă automat: fie apare în prea puține poze, fie cea mai bună față a ei e prea
                  neclară. Apasă mai sus dacă vrei totuși să apară.
                </p>
              )}
            </div>
          </div>
        )}

        <p className="mb-3.5 text-[12.5px] text-muted">
          Pozele în care apare această persoană. Treci cu mouse-ul peste o poză ca să o alegi drept
          poză principală, sau scoate-o de la această persoană cu „×”.
        </p>

        {photos.length === 0 && <p className="text-sm text-muted">Nicio poză asociată.</p>}

        <div className="grid grid-cols-3 gap-3 sm:grid-cols-5">
          {photos.map((photo) => {
            const isCover = person?.cover_photo_id === photo.id
            return (
              <div key={photo.id} className="group relative aspect-square overflow-hidden rounded-lg bg-border">
                <img src={photo.thumbnail_url} alt="" className="h-full w-full object-cover" loading="lazy" />
                <button
                  type="button"
                  onClick={() => handleRemovePhoto(photo.id)}
                  className="absolute top-1.5 right-1.5 flex h-6 w-6 items-center justify-center rounded-full bg-black/60 text-white opacity-0 transition-opacity group-hover:opacity-100"
                  aria-label="Scoate poza de la această persoană"
                >
                  <svg width="10" height="10" viewBox="0 0 24 24" fill="none">
                    <path d="M5 5l14 14M19 5L5 19" stroke="#fff" strokeWidth="2.4" strokeLinecap="round" />
                  </svg>
                </button>
                <button
                  type="button"
                  onClick={() => patchPerson({ cover_photo: photo.id })}
                  disabled={isCover}
                  className={`absolute inset-x-0 bottom-0 py-1 text-[10.5px] transition-opacity ${
                    isCover
                      ? 'bg-gold text-on-ink opacity-100'
                      : 'bg-black/55 text-white opacity-0 group-hover:opacity-100'
                  }`}
                >
                  {isCover ? 'Poză principală' : 'Setează ca poză principală'}
                </button>
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
