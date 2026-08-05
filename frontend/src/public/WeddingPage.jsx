import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { api, API_BASE } from '../lib/api'
import Hero from './Hero'
import StickyNav from './StickyNav'
import PeopleGrid from './PeopleGrid'
import JustifiedGrid from './JustifiedGrid'
import Lightbox from './Lightbox'
import ShareModal from './ShareModal'

export default function WeddingPage() {
  const { slug } = useParams()
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [activeTab, setActiveTab] = useState('persoane')
  const [folderPhotos, setFolderPhotos] = useState({})
  const [lightbox, setLightbox] = useState(null) // { photos, index }
  const [sharingPage, setSharingPage] = useState(false)

  useEffect(() => {
    api
      .get(`/api/public/weddings/${slug}/`)
      .then(setData)
      .catch((err) => setError(err.message))
  }, [slug])

  useEffect(() => {
    if (typeof activeTab !== 'number') return
    if (folderPhotos[activeTab]) return
    api.get(`/api/public/weddings/${slug}/folders/${activeTab}/photos/`).then((photos) => {
      setFolderPhotos((prev) => ({ ...prev, [activeTab]: photos }))
    })
  }, [activeTab, slug, folderPhotos])

  async function handleSelectPerson(person) {
    const photos = await api.get(`/api/public/weddings/${slug}/people/${person.id}/photos/`)
    if (photos.length) {
      setLightbox({
        photos,
        index: 0,
        zipUrl: `${API_BASE}/api/public/weddings/${slug}/people/${person.id}/photos/zip/`,
      })
    }
  }

  function handleSelectFolderPhoto(index) {
    setLightbox({
      photos: folderPhotos[activeTab],
      index,
      zipUrl: `${API_BASE}/api/public/weddings/${slug}/folders/${activeTab}/photos/zip/`,
    })
  }

  function navigateLightbox(delta) {
    setLightbox((prev) => {
      if (!prev) return prev
      const next = prev.index + delta
      if (next < 0 || next >= prev.photos.length) return prev
      return { ...prev, index: next }
    })
  }

  if (error) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-bg px-6 text-center font-sans text-ink">
        <p className="text-sm text-muted">Nunta nu a fost găsită.</p>
      </div>
    )
  }
  if (!data) {
    return <div className="flex min-h-screen items-center justify-center bg-bg font-sans text-sm text-muted">Se încarcă...</div>
  }

  const { wedding, folders, people } = data

  return (
    <div className="min-h-screen bg-bg font-sans text-ink">
      <Hero wedding={wedding} />

      <StickyNav
        folders={folders}
        activeTab={activeTab}
        onTabChange={setActiveTab}
        onShare={() => setSharingPage(true)}
        downloadUrl={
          typeof activeTab === 'number'
            ? `${API_BASE}/api/public/weddings/${slug}/folders/${activeTab}/photos/zip/`
            : null
        }
      />

      {activeTab === 'persoane' ? (
        <PeopleGrid people={people} onSelectPerson={handleSelectPerson} />
      ) : (
        <JustifiedGrid photos={folderPhotos[activeTab] || []} onSelectPhoto={handleSelectFolderPhoto} />
      )}

      {lightbox && (
        <Lightbox
          photos={lightbox.photos}
          index={lightbox.index}
          onClose={() => setLightbox(null)}
          onNavigate={navigateLightbox}
          zipUrl={lightbox.zipUrl}
        />
      )}

      {sharingPage && <ShareModal url={window.location.href} onClose={() => setSharingPage(false)} />}
    </div>
  )
}
