import { useEffect, useMemo, useState } from 'react'
import { useParams } from 'react-router-dom'
import { api, API_BASE } from '../lib/api'
import { useFavorites } from '../lib/useFavorites'
import Hero from './Hero'
import StickyNav from './StickyNav'
import JustifiedGrid from './JustifiedGrid'
import Lightbox from './Lightbox'
import ShareModal from './ShareModal'
import PeopleModal from './PeopleModal'
import ReviewModal from './ReviewModal'

const ALL_TAB = 'all'
const FAVORITES_TAB = 'favorites'

export default function WeddingPage() {
  const { slug } = useParams()
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [activeTab, setActiveTab] = useState(null)
  const [photosByTab, setPhotosByTab] = useState({})
  const [lightboxIndex, setLightboxIndex] = useState(null)
  const [shareUrl, setShareUrl] = useState(null)
  const [peopleOpen, setPeopleOpen] = useState(false)
  const [reviewOpen, setReviewOpen] = useState(false)

  const favorites = useFavorites(slug)

  useEffect(() => {
    api
      .get(`/api/public/weddings/${slug}/`)
      .then((payload) => {
        setData(payload)
        // Land on Highlights when the photographer curated one; otherwise fall
        // straight through to the full gallery so guests never meet an empty tab.
        const highlights = payload.folders.find((f) => f.kind === 'highlights')
        const wantsHighlights = payload.wedding.landing_tab !== ALL_TAB
        setActiveTab(wantsHighlights && highlights ? highlights.id : ALL_TAB)
      })
      .catch((err) => setError(err.message))
  }, [slug])

  // Favourites are assembled from the full gallery, which has to be loaded
  // even if the guest never opened the "Toate pozele" tab.
  useEffect(() => {
    if (activeTab === null || activeTab === FAVORITES_TAB) return
    setPhotosByTab((prev) => {
      if (prev[activeTab]) return prev
      const path =
        activeTab === ALL_TAB
          ? `/api/public/weddings/${slug}/photos/`
          : `/api/public/weddings/${slug}/folders/${activeTab}/photos/`
      api
        .get(path)
        .then((photos) => setPhotosByTab((cache) => ({ ...cache, [activeTab]: photos })))
        .catch(() => {})
      return prev
    })
  }, [activeTab, slug])

  useEffect(() => {
    if (activeTab !== FAVORITES_TAB || photosByTab[ALL_TAB]) return
    api
      .get(`/api/public/weddings/${slug}/photos/`)
      .then((photos) => setPhotosByTab((cache) => ({ ...cache, [ALL_TAB]: photos })))
      .catch(() => {})
  }, [activeTab, slug, photosByTab])

  const photos = useMemo(() => {
    if (activeTab === FAVORITES_TAB) {
      return (photosByTab[ALL_TAB] || []).filter((p) => favorites.isFavorite(p.id))
    }
    return photosByTab[activeTab] || []
  }, [activeTab, photosByTab, favorites])

  function navigateLightbox(delta) {
    setLightboxIndex((prev) => {
      if (prev === null) return prev
      const next = prev + delta
      if (next < 0 || next >= photos.length) return prev
      return next
    })
  }

  function sharePhoto(photo) {
    setShareUrl(`${window.location.origin}/nunta/${slug}?foto=${photo.id}`)
  }

  if (error) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-bg px-6 text-center font-sans text-ink">
        <p className="max-w-sm text-sm text-muted">
          {error.includes('expirat') ? error : 'Nunta nu a fost găsită.'}
        </p>
      </div>
    )
  }
  if (!data) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-bg font-sans text-sm text-muted">
        Se încarcă...
      </div>
    )
  }

  const { wedding, folders, people } = data

  // "Toate pozele" leads: it's the one tab every gallery has, so it gives the
  // row a stable first item instead of shifting as folders are added.
  const tabs = [
    { key: ALL_TAB, label: 'Toate pozele' },
    ...folders.map((folder) => ({ key: folder.id, label: folder.title })),
  ]

  const folderZip = (id) => `${API_BASE}/api/public/weddings/${slug}/folders/${id}/photos/zip/`
  const allZip = `${API_BASE}/api/public/weddings/${slug}/photos/zip/`
  const currentFolder = folders.find((f) => f.key === activeTab || f.id === activeTab)

  const downloadOptions = [
    { key: 'all', label: 'Toată galeria', onSelect: () => window.open(allZip, '_blank') },
    ...(currentFolder
      ? [
          {
            key: 'folder',
            label: `Folderul „${currentFolder.title}”`,
            onSelect: () => window.open(folderZip(currentFolder.id), '_blank'),
          },
        ]
      : []),
    {
      key: 'favorites',
      label: `Favoritele mele (${favorites.count})`,
      disabled: favorites.count === 0,
      onSelect: () => setActiveTab(FAVORITES_TAB),
    },
  ]

  return (
    <div className="min-h-screen bg-bg font-sans text-ink">
      <Hero wedding={wedding} />

      <StickyNav
        tabs={tabs}
        activeTab={activeTab}
        onTabChange={(tab) => {
          setActiveTab(tab)
          setLightboxIndex(null)
        }}
        onShare={() => setShareUrl(window.location.href)}
        onOpenPeople={() => setPeopleOpen(true)}
        onOpenReview={() => setReviewOpen(true)}
        onDownload={{ options: downloadOptions }}
        peopleCount={people.length}
        favoritesCount={favorites.count}
        expiresAt={wedding.expires_at}
      />

      {activeTab === FAVORITES_TAB && photos.length === 0 ? (
        <p className="px-5 py-16 text-center text-sm text-muted">
          Nicio poză favorită încă. Apasă inima de pe o poză ca să o salvezi aici.
        </p>
      ) : (
        <JustifiedGrid
          photos={photos}
          onSelectPhoto={setLightboxIndex}
          isFavorite={favorites.isFavorite}
          onToggleFavorite={favorites.toggle}
          onShare={sharePhoto}
        />
      )}

      {lightboxIndex !== null && photos[lightboxIndex] && (
        <Lightbox
          photos={photos}
          index={lightboxIndex}
          onClose={() => setLightboxIndex(null)}
          onNavigate={navigateLightbox}
          isFavorite={favorites.isFavorite(photos[lightboxIndex].id)}
          onToggleFavorite={() => favorites.toggle(photos[lightboxIndex].id)}
          onShare={() => sharePhoto(photos[lightboxIndex])}
        />
      )}

      {peopleOpen && (
        <PeopleModal people={people} slug={slug} onClose={() => setPeopleOpen(false)} />
      )}

      {reviewOpen && <ReviewModal slug={slug} onClose={() => setReviewOpen(false)} />}

      {shareUrl && <ShareModal url={shareUrl} onClose={() => setShareUrl(null)} />}
    </div>
  )
}
