import { useEffect, useMemo, useState } from 'react'
import { api } from '../lib/api'

const PAGE_SIZE = 60

/**
 * Picker for adding gallery photos to a folder.
 *
 * Photos already in the folder stay visible but marked, rather than being
 * filtered out — seeing "already added" is what tells the photographer they've
 * covered a stretch of the shoot, and a silently shorter list would just look
 * like photos were missing.
 */
export default function AddPhotosToFolderModal({ weddingId, folderId, existingIds, onClose, onAdded }) {
  const [photos, setPhotos] = useState(null)
  const [selected, setSelected] = useState(() => new Set())
  const [visible, setVisible] = useState(PAGE_SIZE)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  const already = useMemo(() => new Set(existingIds), [existingIds])

  useEffect(() => {
    api
      .get(`/api/admin/weddings/${weddingId}/photos/`)
      .then(setPhotos)
      .catch((err) => setError(err.message))
  }, [weddingId])

  function toggle(photoId) {
    if (already.has(photoId)) return
    setSelected((current) => {
      const next = new Set(current)
      next.has(photoId) ? next.delete(photoId) : next.add(photoId)
      return next
    })
  }

  async function handleAdd() {
    setSaving(true)
    setError('')
    try {
      // The API adds one photo at a time; batches are kept small so a big
      // selection doesn't open hundreds of parallel requests at once.
      const ids = [...selected]
      for (let i = 0; i < ids.length; i += 10) {
        await Promise.all(
          ids.slice(i, i + 10).map((photoId) =>
            api.post(`/api/admin/folders/${folderId}/photos/${photoId}/`),
          ),
        )
      }
      onAdded(ids)
    } catch (err) {
      setError(err.message)
      setSaving(false)
    }
  }

  const remaining = photos ? photos.length - visible : 0

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 px-5" onClick={onClose}>
      <div
        className="flex max-h-[85vh] w-full max-w-4xl flex-col rounded-xl bg-bg p-6"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-4 flex items-center justify-between gap-4">
          <div>
            <h2 className="font-serif text-2xl text-ink">Adaugă poze în folder</h2>
            <p className="mt-1 text-[12.5px] text-muted">
              Apasă pozele pe care vrei să le adaugi. Cele deja în folder sunt marcate.
            </p>
          </div>
          <button type="button" onClick={onClose} aria-label="Închide" className="text-muted hover:text-ink">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none">
              <path d="M5 5l14 14M19 5L5 19" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
            </svg>
          </button>
        </div>

        {error && <p className="mb-3 text-sm text-danger">{error}</p>}
        {!photos && !error && <p className="text-sm text-muted">Se încarcă...</p>}

        <div className="min-h-0 flex-1 overflow-y-auto">
          <div className="grid grid-cols-3 gap-3 sm:grid-cols-5 md:grid-cols-6">
            {photos?.slice(0, visible).map((photo) => {
              const isIn = already.has(photo.id)
              const isSelected = selected.has(photo.id)
              return (
                <button
                  key={photo.id}
                  type="button"
                  onClick={() => toggle(photo.id)}
                  disabled={isIn}
                  className={`relative aspect-square overflow-hidden rounded-lg bg-border ${
                    isIn ? 'cursor-default' : 'cursor-pointer'
                  }`}
                >
                  <img
                    src={photo.thumbnail_url}
                    alt=""
                    loading="lazy"
                    className={`h-full w-full object-cover ${isIn ? 'opacity-40' : ''}`}
                  />

                  {isIn && (
                    <span className="absolute inset-x-0 bottom-0 bg-black/60 py-1 text-[10.5px] text-white">
                      Deja în folder
                    </span>
                  )}

                  {isSelected && (
                    <span className="absolute inset-0 flex items-center justify-center bg-gold/35 ring-2 ring-gold ring-inset">
                      <span className="flex h-7 w-7 items-center justify-center rounded-full bg-gold text-on-ink">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none">
                          <path d="M5 13l4 4L19 7" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
                        </svg>
                      </span>
                    </span>
                  )}
                </button>
              )
            })}
          </div>

          {remaining > 0 && (
            <button
              type="button"
              onClick={() => setVisible((v) => v + PAGE_SIZE)}
              className="mx-auto mt-4 block rounded-md border border-border px-5 py-2 text-sm text-muted hover:text-ink"
            >
              Arată încă {Math.min(remaining, PAGE_SIZE)} din {remaining}
            </button>
          )}
        </div>

        <div className="mt-5 flex items-center justify-between gap-4 border-t border-border pt-4">
          <span className="text-[13px] text-muted">
            {selected.size === 0 ? 'Nicio poză selectată' : `${selected.size} selectate`}
          </span>
          <div className="flex gap-3">
            <button
              type="button"
              onClick={onClose}
              className="rounded-md border border-border px-5 py-2.5 text-sm text-muted"
            >
              Anulează
            </button>
            <button
              type="button"
              onClick={handleAdd}
              disabled={selected.size === 0 || saving}
              className="rounded-md bg-ink px-5 py-2.5 text-sm text-on-ink disabled:opacity-50"
            >
              {saving ? 'Se adaugă...' : `Adaugă ${selected.size || ''}`.trim()}
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
