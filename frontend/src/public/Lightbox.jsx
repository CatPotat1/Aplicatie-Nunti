import { useEffect, useState } from 'react'
import ShareModal from './ShareModal'

export default function Lightbox({ photos, index, onClose, onNavigate, zipUrl }) {
  const [liked, setLiked] = useState(false)
  const [sharing, setSharing] = useState(false)
  const photo = photos[index]

  useEffect(() => {
    setLiked(false)
  }, [index])

  useEffect(() => {
    function onKeyDown(e) {
      if (e.key === 'Escape') onClose()
      if (e.key === 'ArrowLeft') onNavigate(-1)
      if (e.key === 'ArrowRight') onNavigate(1)
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [onClose, onNavigate])

  if (!photo) return null

  return (
    <div className="fixed inset-0 z-40 flex flex-col bg-black/95">
      <div className="flex items-center justify-end gap-5 px-5 py-4">
        <button
          type="button"
          onClick={() => setLiked((v) => !v)}
          aria-label="Apreciază"
          className="text-white"
        >
          <svg width="21" height="21" viewBox="0 0 24 24" fill={liked ? '#fff' : 'none'}>
            <path
              d="M12 21s-7.5-4.6-10-9.1C.5 8.4 2.2 4.8 5.8 4.1 8 3.7 10 4.8 12 7c2-2.2 4-3.3 6.2-2.9 3.6.7 5.3 4.3 3.8 7.8C19.5 16.4 12 21 12 21Z"
              stroke="#fff"
              strokeWidth="1.4"
            />
          </svg>
        </button>
        <button type="button" onClick={() => setSharing(true)} aria-label="Distribuie" className="text-white">
          <svg width="19" height="19" viewBox="0 0 24 24" fill="none">
            <path
              d="M17 8a3 3 0 1 0-2.83-4H14a3 3 0 0 0 .16 2.1L8.9 9.09a3 3 0 1 0 0 5.82l5.25 3.09A3 3 0 1 0 17 16a2.98 2.98 0 0 0-2.16.92L9.6 13.83a3 3 0 0 0 0-3.66l5.24-3.09c.55.57 1.32.92 2.16.92Z"
              stroke="#fff"
              strokeWidth="1.3"
            />
          </svg>
        </button>
        {zipUrl && (
          <a href={zipUrl} download aria-label="Descarcă toate pozele ca ZIP" className="text-white">
            <svg width="19" height="19" viewBox="0 0 24 24" fill="none">
              <path d="M12 4v11M12 15l-4-4M12 15l4-4" stroke="#fff" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" />
              <path d="M5 17v2a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-2" stroke="#fff" strokeWidth="1.4" strokeLinecap="round" />
            </svg>
          </a>
        )}
        <button type="button" onClick={onClose} aria-label="Închide" className="text-white">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none">
            <path d="M5 5l14 14M19 5L5 19" stroke="#fff" strokeWidth="1.6" strokeLinecap="round" />
          </svg>
        </button>
      </div>

      <div className="relative flex flex-1 items-center justify-center px-4 pb-6">
        {index > 0 && (
          <button
            type="button"
            onClick={() => onNavigate(-1)}
            className="absolute left-2 top-1/2 -translate-y-1/2 p-2 text-white/70 hover:text-white sm:left-5"
            aria-label="Poza anterioară"
          >
            <svg width="26" height="26" viewBox="0 0 24 24" fill="none">
              <path d="M15 6l-6 6 6 6" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </button>
        )}

        <img
          src={photo.image_url}
          alt=""
          className="max-h-full max-w-full rounded-sm object-contain"
        />

        {index < photos.length - 1 && (
          <button
            type="button"
            onClick={() => onNavigate(1)}
            className="absolute right-2 top-1/2 -translate-y-1/2 p-2 text-white/70 hover:text-white sm:right-5"
            aria-label="Poza următoare"
          >
            <svg width="26" height="26" viewBox="0 0 24 24" fill="none">
              <path d="M9 6l6 6-6 6" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </button>
        )}
      </div>

      {sharing && <ShareModal url={photo.image_url} onClose={() => setSharing(false)} />}
    </div>
  )
}
