/**
 * The share / download / favourite row that appears over a photo on hover.
 *
 * Rendered on top of the grid tile rather than inside its button, so the
 * actions don't trigger the lightbox — each one stops propagation.
 */
export default function PhotoActions({ photo, isFavorite, onToggleFavorite, onShare, className = '' }) {
  const stop = (fn) => (e) => {
    e.preventDefault()
    e.stopPropagation()
    fn()
  }

  return (
    <div
      className={`pointer-events-none absolute inset-x-0 bottom-0 flex justify-end gap-3 bg-gradient-to-t from-black/55 to-transparent px-3 pt-8 pb-2.5 opacity-0 transition-opacity group-hover:opacity-100 focus-within:opacity-100 ${className}`}
    >
      <button
        type="button"
        onClick={stop(onShare)}
        aria-label="Distribuie poza"
        className="pointer-events-auto text-white/90 hover:text-white"
      >
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none">
          <path
            d="M17 8a3 3 0 1 0-2.83-4H14a3 3 0 0 0 .16 2.1L8.9 9.09a3 3 0 1 0 0 5.82l5.25 3.09A3 3 0 1 0 17 16a2.98 2.98 0 0 0-2.16.92L9.6 13.83a3 3 0 0 0 0-3.66l5.24-3.09c.55.57 1.32.92 2.16.92Z"
            stroke="currentColor"
            strokeWidth="1.5"
          />
        </svg>
      </button>

      <a
        href={photo.image_url}
        download
        onClick={(e) => e.stopPropagation()}
        aria-label="Descarcă poza"
        className="pointer-events-auto text-white/90 hover:text-white"
      >
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none">
          <path d="M12 4v11M12 15l-4-4M12 15l4-4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M5 17v2a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-2" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
        </svg>
      </a>

      <button
        type="button"
        onClick={stop(onToggleFavorite)}
        aria-label={isFavorite ? 'Scoate de la favorite' : 'Adaugă la favorite'}
        aria-pressed={isFavorite}
        className="pointer-events-auto text-white/90 hover:text-white"
      >
        <svg width="18" height="18" viewBox="0 0 24 24" fill={isFavorite ? 'currentColor' : 'none'}>
          <path
            d="M12 21s-7.5-4.6-10-9.1C.5 8.4 2.2 4.8 5.8 4.1 8 3.7 10 4.8 12 7c2-2.2 4-3.3 6.2-2.9 3.6.7 5.3 4.3 3.8 7.8C19.5 16.4 12 21 12 21Z"
            stroke="currentColor"
            strokeWidth="1.5"
          />
        </svg>
      </button>
    </div>
  )
}
