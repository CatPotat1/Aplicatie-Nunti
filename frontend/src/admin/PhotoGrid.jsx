import { useState } from 'react'

// ~4 rows at the widest grid breakpoint (4 cols) — an approximation since the
// grid is responsive, but the point is avoiding hundreds/thousands of DOM
// nodes up front, not pixel-perfect row counting.
const DEFAULT_VISIBLE = 16

export default function PhotoGrid({ photos, coverPhotoId, onSetCover }) {
  const [expanded, setExpanded] = useState(false)

  if (!photos?.length) return null

  const visible = expanded ? photos : photos.slice(0, DEFAULT_VISIBLE)
  const hiddenCount = photos.length - visible.length

  return (
    <div className="grid grid-cols-3 gap-3 sm:grid-cols-4">
      {visible.map((p) => (
        <div key={p.id} className="group relative aspect-square overflow-hidden rounded-lg bg-border">
          <img src={p.thumbnail_url} alt="" className="h-full w-full object-cover" loading="lazy" />

          {p.processing_status === 'pending' && (
            <div className="absolute inset-0 flex items-center justify-center bg-black/35">
              <div className="h-5 w-5 animate-spin rounded-full border-2 border-white/40 border-t-white" />
            </div>
          )}
          {p.processing_status === 'failed' && (
            <div className="absolute inset-0 flex items-center justify-center bg-black/45">
              <span className="text-[11px] text-white">Eroare procesare</span>
            </div>
          )}

          {onSetCover && (
            <button
              type="button"
              onClick={() => onSetCover(p.id)}
              className={`absolute bottom-0 left-0 right-0 py-1 text-[10.5px] opacity-0 transition-opacity group-hover:opacity-100 ${
                coverPhotoId === p.id ? 'bg-gold text-on-ink opacity-100' : 'bg-black/55 text-white'
              }`}
            >
              {coverPhotoId === p.id ? 'Poză de copertă' : 'Setează ca copertă'}
            </button>
          )}
        </div>
      ))}

      {hiddenCount > 0 && (
        <button
          type="button"
          onClick={() => setExpanded(true)}
          className="flex aspect-square items-center justify-center rounded-lg bg-border text-sm text-muted hover:text-ink"
        >
          +{hiddenCount} poze
        </button>
      )}
    </div>
  )
}
