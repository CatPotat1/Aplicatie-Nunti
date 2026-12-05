import { useEffect, useRef, useState } from 'react'
import PhotoActions from './PhotoActions'

const GAP = 6 // px — kept in sync with the gap used in the row/item layout below
const FALLBACK_ASPECT = 1.5 // used if a photo's width/height aren't known yet

// Taller rows mean fewer photos side by side, which is what makes each one
// big enough to actually read at a glance. Scales with the viewport so a wide
// desktop doesn't end up with eight tiny frames per row.
function targetRowHeight(containerWidth) {
  // On a phone the target is deliberately taller than the screen is wide, so a
  // landscape photo fills the row on its own. Packing two of them side by side
  // leaves each about 140px tall — too small to make out faces, which is the
  // whole reason a guest is scrolling.
  if (containerWidth < 480) return 300
  if (containerWidth < 900) return 280
  if (containerWidth < 1400) return 360
  return Math.min(460, containerWidth / 3.2)
}

function computeRows(photos, containerWidth) {
  if (!containerWidth) return []
  const rowHeight = targetRowHeight(containerWidth)
  const maxHeight = rowHeight * 1.35

  const rows = []
  let current = []
  let aspectSum = 0

  photos.forEach((photo, index) => {
    const aspect = photo.width && photo.height ? photo.width / photo.height : FALLBACK_ASPECT
    current.push({ photo, aspect, index })
    aspectSum += aspect

    const rowWidthAtTarget = aspectSum * rowHeight + (current.length - 1) * GAP
    if (rowWidthAtTarget >= containerWidth) {
      const availableWidth = containerWidth - (current.length - 1) * GAP
      rows.push({ items: current, height: availableWidth / aspectSum, isFull: true })
      current = []
      aspectSum = 0
    }
  })

  if (current.length) {
    // Leftover partial row — keep it near the target height rather than
    // stretching a couple of photos to fill the full row width.
    rows.push({ items: current, height: Math.min(rowHeight, maxHeight), isFull: false })
  }

  return rows
}

export default function JustifiedGrid({ photos, onSelectPhoto, isFavorite, onToggleFavorite, onShare }) {
  const containerRef = useRef(null)
  const [width, setWidth] = useState(
    typeof window !== 'undefined' ? window.innerWidth : 0,
  )

  useEffect(() => {
    const el = containerRef.current
    if (!el) return
    const observer = new ResizeObserver((entries) => {
      setWidth(entries[0].contentRect.width)
    })
    observer.observe(el)
    return () => observer.disconnect()
  }, [])

  if (!photos.length) {
    return <p className="px-5 py-10 text-center text-sm text-muted">Nicio poză aici încă.</p>
  }

  const rows = computeRows(photos, width)

  return (
    <div ref={containerRef} className="flex flex-col gap-1.5 px-1.5 py-1.5">
      {rows.map((row, rowIndex) => (
        <div key={rowIndex} className="flex gap-1.5">
          {row.items.map(({ photo, aspect, index }) => (
            <div
              key={photo.id}
              className="group relative min-w-0 overflow-hidden rounded-[2px]"
              // Widths come from flex-grow in proportion to each photo's aspect
              // rather than computed pixels: fractional pixel widths round up
              // independently and a row of them ends up a few pixels wider than
              // the page, which is what put a horizontal scrollbar under the
              // gallery. Letting flexbox divide the row makes it exact.
              style={
                row.isFull
                  ? { height: row.height, flexGrow: aspect, flexBasis: 0 }
                  : // A trailing partial row shouldn't stretch to fill the width —
                    // it keeps its natural size and simply ends early.
                    { height: row.height, width: row.height * aspect, flexShrink: 0 }
              }
            >
              <button
                type="button"
                onClick={() => onSelectPhoto(index)}
                className="block h-full w-full"
                aria-label="Deschide poza"
              >
                <img
                  src={photo.thumbnail_url}
                  alt=""
                  className="h-full w-full object-cover"
                  loading="lazy"
                />
              </button>
              {onToggleFavorite && (
                <PhotoActions
                  photo={photo}
                  isFavorite={isFavorite?.(photo.id)}
                  onToggleFavorite={() => onToggleFavorite(photo.id)}
                  onShare={() => onShare(photo)}
                />
              )}
            </div>
          ))}
        </div>
      ))}
    </div>
  )
}
