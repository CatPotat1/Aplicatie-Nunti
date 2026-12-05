import { useEffect } from 'react'
import { Link } from 'react-router-dom'

export default function PeopleModal({ people, slug, onClose }) {
  useEffect(() => {
    function onKeyDown(e) {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [onClose])

  return (
    <div
      className="fixed inset-0 z-40 flex items-start justify-center overflow-y-auto bg-black/50 px-4 py-10"
      onClick={onClose}
    >
      <div
        className="w-full max-w-4xl rounded-xl bg-surface px-6 py-8 sm:px-10"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-7 flex items-start justify-between gap-4">
          <div>
            <h2 className="font-serif text-2xl text-ink">Persoane în galerie</h2>
            <p className="mt-1 text-[13px] text-muted">
              Apasă pe o persoană ca să vezi toate pozele în care apare.
            </p>
          </div>
          <button type="button" onClick={onClose} aria-label="Închide" className="shrink-0 text-muted hover:text-ink">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none">
              <path d="M5 5l14 14M19 5L5 19" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
            </svg>
          </button>
        </div>

        <div className="grid grid-cols-3 gap-x-4 gap-y-6 sm:grid-cols-5">
          {people.map((person) => (
            <Link
              key={person.id}
              to={`/nunta/${slug}/persoane/${person.id}`}
              className="flex flex-col items-center gap-2"
            >
              <div
                className="aspect-square w-full rounded-full bg-cover bg-center transition-transform hover:scale-[1.04]"
                style={{
                  backgroundImage: person.cover_image_url ? `url(${person.cover_image_url})` : undefined,
                  backgroundColor: 'var(--color-border)',
                }}
              />
              <span className="flex flex-col items-center leading-tight">
                {person.name && <span className="text-[12.5px] text-ink">{person.name}</span>}
                <span className="text-[12px] text-muted">
                  {person.photos_count} {person.photos_count === 1 ? 'poză' : 'poze'}
                </span>
              </span>
            </Link>
          ))}
        </div>
      </div>
    </div>
  )
}
