import { useCallback, useEffect, useRef, useState } from 'react'

const ZOOM_STEPS = [1, 2, 3]

export default function Lightbox({
  photos,
  index,
  onClose,
  onNavigate,
  isFavorite,
  onToggleFavorite,
  onShare,
}) {
  const photo = photos[index]
  const [zoom, setZoom] = useState(1)
  const [offset, setOffset] = useState({ x: 0, y: 0 })
  const [dragging, setDragging] = useState(false)
  const dragRef = useRef(null)
  const frameRef = useRef(null)

  const resetView = useCallback(() => {
    setZoom(1)
    setOffset({ x: 0, y: 0 })
  }, [])

  // A new photo always starts un-zoomed and centred.
  useEffect(resetView, [index, resetView])

  // The lightbox covers the page, but the page underneath keeps its own
  // scrollbars — which is why the gallery's scrollbar was still visible and
  // scrolling the background instead of the photo.
  useEffect(() => {
    const previous = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      document.body.style.overflow = previous
    }
  }, [])

  useEffect(() => {
    function onKeyDown(e) {
      if (e.key === 'Escape') onClose()
      if (e.key === 'ArrowLeft') onNavigate(-1)
      if (e.key === 'ArrowRight') onNavigate(1)
      if (e.key === '+' || e.key === '=') setZoom((z) => nextZoom(z, 1))
      if (e.key === '-') setZoom((z) => nextZoom(z, -1))
      if (e.key === '0') resetView()
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [onClose, onNavigate, resetView])

  function nextZoom(current, direction) {
    const i = ZOOM_STEPS.indexOf(current)
    const next = ZOOM_STEPS[Math.min(Math.max(i + direction, 0), ZOOM_STEPS.length - 1)]
    if (next === 1) setOffset({ x: 0, y: 0 })
    return next
  }

  /**
   * Zooms so the point under the cursor stays under the cursor.
   *
   * The image is centred and transformed as translate(offset) scale(zoom), so
   * the image-space point beneath the pointer is (p - centre - offset) / zoom.
   * Solving for the offset that keeps that same point in place at the new zoom
   * gives the expression below — without it, zooming always pulls the middle
   * of the photo towards you instead of the detail you aimed at.
   */
  function zoomAtPoint(nextValue, clientX, clientY) {
    const rect = frameRef.current?.getBoundingClientRect()
    if (!rect) {
      setZoom(nextValue)
      return
    }
    const centreX = rect.left + rect.width / 2
    const centreY = rect.top + rect.height / 2

    setOffset((current) => {
      if (nextValue === 1) return { x: 0, y: 0 }
      const imageX = (clientX - centreX - current.x) / zoom
      const imageY = (clientY - centreY - current.y) / zoom
      return {
        x: clientX - centreX - nextValue * imageX,
        y: clientY - centreY - nextValue * imageY,
      }
    })
    setZoom(nextValue)
  }

  function handlePointerDown(e) {
    dragRef.current = {
      startX: e.clientX,
      startY: e.clientY,
      baseX: offset.x,
      baseY: offset.y,
      moved: false,
    }
    if (zoom > 1) {
      e.currentTarget.setPointerCapture(e.pointerId)
      setDragging(true)
    }
  }

  function handlePointerMove(e) {
    const drag = dragRef.current
    if (!drag) return
    const dx = e.clientX - drag.startX
    const dy = e.clientY - drag.startY
    if (Math.abs(dx) > 3 || Math.abs(dy) > 3) drag.moved = true
    if (zoom === 1) return
    setOffset({ x: drag.baseX + dx, y: drag.baseY + dy })
  }

  function handlePointerUp(e) {
    const drag = dragRef.current
    dragRef.current = null
    setDragging(false)
    // A click that panned the photo shouldn't also toggle the zoom.
    if (drag && !drag.moved) {
      zoomAtPoint(zoom === 1 ? 2 : 1, e.clientX, e.clientY)
    }
  }

  function handleWheel(e) {
    e.preventDefault()
    const direction = e.deltaY < 0 ? 1 : -1
    const next = nextZoom(zoom, direction)
    if (next !== zoom) zoomAtPoint(next, e.clientX, e.clientY)
  }

  if (!photo) return null

  const iconButton =
    'flex h-9 w-9 items-center justify-center rounded-full text-white transition-colors hover:bg-white/15'
  const arrowButton =
    'group absolute top-1/2 z-10 flex h-12 w-12 -translate-y-1/2 items-center justify-center rounded-full bg-black/45 text-white ring-1 ring-white/25 backdrop-blur-sm transition-all duration-200 hover:scale-110 hover:bg-black/75 hover:ring-white/50 active:scale-95 sm:h-14 sm:w-14'

  return (
    <div className="fixed inset-0 z-50 flex flex-col overscroll-contain bg-black/95">
      <div className="flex shrink-0 items-center justify-end gap-2 px-4 py-3">
        <div className="mr-auto flex items-center gap-2 pl-1 text-[13px] text-white/60">
          {index + 1} / {photos.length}
        </div>

        <button
          type="button"
          onClick={() => setZoom((z) => nextZoom(z, -1))}
          disabled={zoom === ZOOM_STEPS[0]}
          aria-label="Micșorează"
          className={`${iconButton} disabled:opacity-30 disabled:hover:bg-transparent`}
        >
          <svg width="19" height="19" viewBox="0 0 24 24" fill="none">
            <circle cx="11" cy="11" r="7" stroke="currentColor" strokeWidth="1.5" />
            <path d="M8 11h6M16.5 16.5L21 21" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
          </svg>
        </button>
        <button
          type="button"
          onClick={() => setZoom((z) => nextZoom(z, 1))}
          disabled={zoom === ZOOM_STEPS[ZOOM_STEPS.length - 1]}
          aria-label="Mărește"
          className={`${iconButton} disabled:opacity-30 disabled:hover:bg-transparent`}
        >
          <svg width="19" height="19" viewBox="0 0 24 24" fill="none">
            <circle cx="11" cy="11" r="7" stroke="currentColor" strokeWidth="1.5" />
            <path d="M8 11h6M11 8v6M16.5 16.5L21 21" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
          </svg>
        </button>

        <button
          type="button"
          onClick={onToggleFavorite}
          aria-label={isFavorite ? 'Scoate de la favorite' : 'Adaugă la favorite'}
          className={iconButton}
        >
          <svg width="20" height="20" viewBox="0 0 24 24" fill={isFavorite ? 'currentColor' : 'none'}>
            <path
              d="M12 21s-7.5-4.6-10-9.1C.5 8.4 2.2 4.8 5.8 4.1 8 3.7 10 4.8 12 7c2-2.2 4-3.3 6.2-2.9 3.6.7 5.3 4.3 3.8 7.8C19.5 16.4 12 21 12 21Z"
              stroke="currentColor"
              strokeWidth="1.4"
            />
          </svg>
        </button>
        <button type="button" onClick={onShare} aria-label="Distribuie" className={iconButton}>
          <svg width="19" height="19" viewBox="0 0 24 24" fill="none">
            <path
              d="M17 8a3 3 0 1 0-2.83-4H14a3 3 0 0 0 .16 2.1L8.9 9.09a3 3 0 1 0 0 5.82l5.25 3.09A3 3 0 1 0 17 16a2.98 2.98 0 0 0-2.16.92L9.6 13.83a3 3 0 0 0 0-3.66l5.24-3.09c.55.57 1.32.92 2.16.92Z"
              stroke="currentColor"
              strokeWidth="1.4"
            />
          </svg>
        </button>
        <a href={photo.image_url} download aria-label="Descarcă poza" className={iconButton}>
          <svg width="19" height="19" viewBox="0 0 24 24" fill="none">
            <path d="M12 4v11M12 15l-4-4M12 15l4-4" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" />
            <path d="M5 17v2a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-2" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
          </svg>
        </a>
        <button type="button" onClick={onClose} aria-label="Închide" className={iconButton}>
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none">
            <path d="M5 5l14 14M19 5L5 19" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
          </svg>
        </button>
      </div>

      <div className="relative min-h-0 flex-1 overflow-hidden">
        {index > 0 && (
          <button
            type="button"
            onClick={() => onNavigate(-1)}
            className={`${arrowButton} left-3 sm:left-6`}
            aria-label="Poza anterioară"
          >
            <svg
              width="26"
              height="26"
              viewBox="0 0 24 24"
              fill="none"
              className="transition-transform duration-200 group-hover:-translate-x-0.5"
            >
              <path d="M15 6l-6 6 6 6" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </button>
        )}

        {/* Clicking the empty space around the photo closes, like every other viewer. */}
        <div ref={frameRef} className="flex h-full w-full items-center justify-center p-4" onClick={onClose}>
          <img
            key={photo.id}
            src={photo.image_url}
            alt=""
            draggable={false}
            onClick={(e) => e.stopPropagation()}
            onPointerDown={handlePointerDown}
            onPointerMove={handlePointerMove}
            onPointerUp={handlePointerUp}
            onPointerCancel={() => {
              dragRef.current = null
              setDragging(false)
            }}
            onWheel={handleWheel}
            className="animate-photo-in max-h-full max-w-full touch-none select-none object-contain"
            style={{
              transform: `translate(${offset.x}px, ${offset.y}px) scale(${zoom})`,
              // Easing the transform makes zooming feel smooth, but during a
              // drag it makes the photo lag behind the cursor and only catch up
              // once the button is released — so panning runs untweened.
              transition: dragging ? 'none' : 'transform 200ms ease-out',
              cursor: zoom > 1 ? (dragging ? 'grabbing' : 'grab') : 'zoom-in',
            }}
          />
        </div>

        {index < photos.length - 1 && (
          <button
            type="button"
            onClick={() => onNavigate(1)}
            className={`${arrowButton} right-3 sm:right-6`}
            aria-label="Poza următoare"
          >
            <svg
              width="26"
              height="26"
              viewBox="0 0 24 24"
              fill="none"
              className="transition-transform duration-200 group-hover:translate-x-0.5"
            >
              <path d="M9 6l6 6-6 6" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </button>
        )}
      </div>
    </div>
  )
}
