import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { DndContext, closestCenter, PointerSensor, useSensor, useSensors } from '@dnd-kit/core'
import { SortableContext, arrayMove, rectSortingStrategy } from '@dnd-kit/sortable'
import { api } from '../lib/api'
import AdminTopBar from './AdminTopBar'
import WeddingSubNav from './WeddingSubNav'
import FolderPhotoTile from './FolderPhotoTile'

export default function FolderDetailPage() {
  const { id, folderId } = useParams()
  const [wedding, setWedding] = useState(null)
  const [folder, setFolder] = useState(null)
  const [photos, setPhotos] = useState([])
  const [error, setError] = useState('')
  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 6 } }))

  useEffect(() => {
    api.get(`/api/admin/weddings/${id}/`).then(setWedding)
    api.get(`/api/admin/folders/${folderId}/`).then(setFolder)
    loadPhotos()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, folderId])

  function loadPhotos() {
    api
      .get(`/api/admin/folders/${folderId}/photos/`)
      .then(setPhotos)
      .catch((err) => setError(err.message))
  }

  async function handleDragEnd(event) {
    const { active, over } = event
    if (!over || active.id === over.id) return

    const oldIndex = photos.findIndex((p) => p.id === active.id)
    const newIndex = photos.findIndex((p) => p.id === over.id)
    const reordered = arrayMove(photos, oldIndex, newIndex)
    setPhotos(reordered)

    try {
      await api.patch(`/api/admin/folders/${folderId}/photos/reorder/`, {
        order: reordered.map((p) => p.id),
      })
    } catch (err) {
      setError(err.message)
      loadPhotos()
    }
  }

  async function handleRemove(photoId) {
    setPhotos((prev) => prev.filter((p) => p.id !== photoId))
    try {
      await api.del(`/api/admin/folders/${folderId}/photos/${photoId}/`)
    } catch (err) {
      setError(err.message)
      loadPhotos()
    }
  }

  return (
    <div className="min-h-screen bg-bg px-8 py-11 font-sans text-ink md:px-14">
      <div className="mx-auto max-w-5xl">
        <AdminTopBar
          label={`Foldere · ${wedding?.title || ''}`}
          title={folder?.title || '...'}
          actions={
            <Link to={`/studio/nunti/${id}/foldere`} className="text-sm text-muted hover:text-ink">
              ← Toate folderele
            </Link>
          }
        />
        {wedding && <WeddingSubNav weddingId={id} slug={wedding.slug} />}

        {error && <p className="mb-4 text-sm text-red-700">{error}</p>}
        {photos.length === 0 && (
          <p className="text-sm text-muted">
            Niciun poză în acest folder încă — adaugă poze din tab-ul „Toate pozele”.
          </p>
        )}
        {photos.length > 0 && (
          <>
            <p className="mb-4 text-[12.5px] text-muted">Trage pozele pentru a le reordona.</p>
            <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={handleDragEnd}>
              <SortableContext items={photos.map((p) => p.id)} strategy={rectSortingStrategy}>
                <div className="grid grid-cols-3 gap-3 sm:grid-cols-5">
                  {photos.map((photo) => (
                    <FolderPhotoTile key={photo.id} photo={photo} onRemove={handleRemove} />
                  ))}
                </div>
              </SortableContext>
            </DndContext>
          </>
        )}
      </div>
    </div>
  )
}
