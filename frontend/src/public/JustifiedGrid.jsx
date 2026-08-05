import { useEffect, useRef, useState } from 'react'

const GAP = 6 // px — kept in sync with the gap used in the row/item layout below
const FALLBACK_ASPECT = 1.5 // used if a photo's width/height aren't known yet

function targetRowHeight(containerWidth) {
  if (containerWidth < 480) return 140
  if (containerWidth < 900) return 200
  return 260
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
      rows.push({ items: current, height: availableWidth / aspectSum })
      current = []
      aspectSum = 0
    }
  })

  if (current.length) {
    // Leftover partial row — keep it near the target height rather than
    // stretching a couple of photos to fill the full row width.
    rows.push({ items: current, height: Math.min(rowHeight, maxHeight) })
  }

  return rows
}

export default function JustifiedGrid({ photos, onSelectPhoto }) {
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
            <button
              key={photo.id}
              type="button"
              onClick={() => onSelectPhoto(index)}
              style={{ height: row.height, width: row.height * aspect, flexShrink: 0 }}
            >
              <img
                src={photo.thumbnail_url}
                alt=""
                className="h-full w-full rounded-[2px] object-cover"
                loading="lazy"
              />
            </button>
          ))}
        </div>
      ))}
    </div>
  )
}
