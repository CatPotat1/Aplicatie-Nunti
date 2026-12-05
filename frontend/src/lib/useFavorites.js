import { useCallback, useEffect, useState } from 'react'

/**
 * Favourites live in the guest's browser, not on the server.
 *
 * There are no guest accounts, so the alternative would be asking for a name
 * and email before anyone can tap a heart — a lot of friction for a feature
 * that's mostly "let me find these again while I scroll". The trade-off is
 * that favourites don't follow the guest to another device, and the
 * photographer never sees them.
 *
 * Keyed per gallery so two weddings open in the same browser stay separate.
 */

const key = (slug) => `favorites:${slug}`

function read(slug) {
  try {
    const raw = localStorage.getItem(key(slug))
    const parsed = raw ? JSON.parse(raw) : []
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

export function useFavorites(slug) {
  const [ids, setIds] = useState(() => (slug ? read(slug) : []))

  useEffect(() => {
    setIds(slug ? read(slug) : [])
  }, [slug])

  // Keep tabs of the same gallery in sync.
  useEffect(() => {
    function onStorage(e) {
      if (e.key === key(slug)) setIds(read(slug))
    }
    window.addEventListener('storage', onStorage)
    return () => window.removeEventListener('storage', onStorage)
  }, [slug])

  const persist = useCallback(
    (next) => {
      setIds(next)
      try {
        localStorage.setItem(key(slug), JSON.stringify(next))
      } catch {
        /* private mode / quota — the heart still works for this session */
      }
    },
    [slug],
  )

  const toggle = useCallback(
    (photoId) => {
      persist(ids.includes(photoId) ? ids.filter((id) => id !== photoId) : [...ids, photoId])
    },
    [ids, persist],
  )

  const isFavorite = useCallback((photoId) => ids.includes(photoId), [ids])

  return { ids, count: ids.length, isFavorite, toggle, clear: () => persist([]) }
}
