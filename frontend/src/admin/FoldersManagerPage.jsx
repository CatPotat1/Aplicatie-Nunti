import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api } from '../lib/api'
import AdminTopBar from './AdminTopBar'
import WeddingSubNav from './WeddingSubNav'

const DEFAULT_VISIBLE = 15 // ~3 rows at the widest breakpoint (5 cols)

export default function FoldersManagerPage() {
  const { id } = useParams()
  const [wedding, setWedding] = useState(null)
  const [folders, setFolders] = useState([])
  const [photos, setPhotos] = useState([])
  const [addingFolder, setAddingFolder] = useState(false)
  const [newTitle, setNewTitle] = useState('')
  const [error, setError] = useState('')
  const [openPickerFor, setOpenPickerFor] = useState(null)
  const [expanded, setExpanded] = useState(false)

  useEffect(() => {
    api.get(`/api/admin/weddings/${id}/`).then(setWedding)
    reloadFolders()
    reloadPhotos()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id])

  useEffect(() => {
    if (openPickerFor === null) return
    function handleClick(e) {
      if (!e.target.closest('[data-folder-picker]')) setOpenPickerFor(null)
    }
    document.addEventListener('click', handleClick)
    return () => document.removeEventListener('click', handleClick)
  }, [openPickerFor])

  function reloadFolders() {
    api.get(`/api/admin/weddings/${id}/folders/`).then(setFolders).catch((err) => setError(err.message))
  }

  function reloadPhotos() {
    api.get(`/api/admin/weddings/${id}/photos/`).then(setPhotos).catch((err) => setError(err.message))
  }

  async function handleCreateFolder(e) {
    e.preventDefault()
    if (!newTitle.trim()) return
    const created = await api.post(`/api/admin/weddings/${id}/folders/`, { title: newTitle.trim() })
    setFolders((prev) => [...prev, created])
    setNewTitle('')
    setAddingFolder(false)
  }

  async function handleDeleteFolder(folderId, e) {
    e.preventDefault()
    e.stopPropagation()
    if (!confirm('Ștergi acest folder? Pozele conținute rămân în galeria nunții.')) return
    await api.del(`/api/admin/folders/${folderId}/`)
    setFolders((prev) => prev.filter((f) => f.id !== folderId))
    setPhotos((prev) => prev.map((p) => ({ ...p, folder_ids: p.folder_ids.filter((fid) => fid !== folderId) })))
  }

  async function toggleFolderOnPhoto(photo, folderId) {
    const has = photo.folder_ids.includes(folderId)
    setOpenPickerFor(null)
    setPhotos((prev) =>
      prev.map((p) =>
        p.id === photo.id
          ? { ...p, folder_ids: has ? p.folder_ids.filter((f) => f !== folderId) : [...p.folder_ids, folderId] }
          : p,
      ),
    )
    try {
      if (has) {
        await api.del(`/api/admin/folders/${folderId}/photos/${photo.id}/`)
      } else {
        await api.post(`/api/admin/folders/${folderId}/photos/${photo.id}/`)
      }
      setFolders((prev) =>
        prev.map((f) => (f.id === folderId ? { ...f, photos_count: f.photos_count + (has ? -1 : 1) } : f)),
      )
    } catch (err) {
      setError(err.message)
      reloadPhotos()
    }
  }

  const visiblePhotos = expanded ? photos : photos.slice(0, DEFAULT_VISIBLE)
  const hiddenCount = photos.length - visiblePhotos.length

  return (
    <div className="min-h-screen bg-bg px-4 py-8 font-sans text-ink sm:px-8 md:px-14 md:py-11">
      <div className="mx-auto max-w-5xl">
        <AdminTopBar
          label={`Foldere · ${wedding?.title || ''}`}
          title="Foldere / Momente"
          actions={
            <button
              type="button"
              onClick={() => setAddingFolder(true)}
              className="rounded-md bg-ink px-5 py-3 text-sm text-on-ink hover:opacity-90"
            >
              + Adaugă folder
            </button>
          }
        />
        {wedding && <WeddingSubNav weddingId={id} slug={wedding.slug} />}

        {error && <p className="mb-4 text-sm text-danger">{error}</p>}

        <div className="mb-11 grid grid-cols-2 gap-4.5 sm:grid-cols-4">
          {folders.map((folder) => (
            <Link
              to={`/studio/nunti/${id}/foldere/${folder.id}`}
              key={folder.id}
              className="group relative block overflow-hidden rounded-lg border border-border bg-surface"
            >
              <div
                className="aspect-[16/10] bg-cover bg-center"
                style={{ backgroundImage: folder.cover_photo_url ? `url(${folder.cover_photo_url})` : undefined, backgroundColor: 'var(--color-border)' }}
              />
              <div className="px-3.5 py-3">
                <div className="font-serif text-[17px]">{folder.title}</div>
                <div className="mt-0.5 text-[12.5px] text-muted">{folder.photos_count} poze</div>
              </div>
              <button
                type="button"
                onClick={(e) => handleDeleteFolder(folder.id, e)}
                className="absolute top-2 right-2 flex h-6 w-6 items-center justify-center rounded-full bg-black/55 text-white opacity-0 transition-opacity group-hover:opacity-100"
                aria-label="Șterge folder"
              >
                <svg width="10" height="10" viewBox="0 0 24 24" fill="none">
                  <path d="M5 5l14 14M19 5L5 19" stroke="#fff" strokeWidth="2.4" strokeLinecap="round" />
                </svg>
              </button>
            </Link>
          ))}

          {addingFolder && (
            <form onSubmit={handleCreateFolder} className="flex flex-col gap-2 rounded-lg border border-dashed border-gold-light bg-surface p-3.5">
              <input
                autoFocus
                value={newTitle}
                onChange={(e) => setNewTitle(e.target.value)}
                placeholder="Titlu folder"
                className="rounded border border-border px-2.5 py-2 text-sm outline-none focus:border-gold"
              />
              <div className="flex gap-2">
                <button type="submit" className="flex-1 rounded bg-ink py-1.5 text-xs text-on-ink">
                  Salvează
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setAddingFolder(false)
                    setNewTitle('')
                  }}
                  className="flex-1 rounded border border-border py-1.5 text-xs text-muted"
                >
                  Anulează
                </button>
              </div>
            </form>
          )}
        </div>

        <p className="mb-3.5 text-[12.5px] text-muted">
          O poză poate face parte din oricâte foldere — folosește butonul „+” de pe fiecare poză.
        </p>
        <div className="grid grid-cols-3 gap-4 sm:grid-cols-5">
          {visiblePhotos.map((photo) => (
            <div key={photo.id} className="relative aspect-square overflow-hidden rounded-lg bg-border">
              <img src={photo.thumbnail_url} alt="" className="h-full w-full object-cover" loading="lazy" />
              <div className="absolute inset-x-0 bottom-0 flex flex-wrap items-center gap-1.5 bg-gradient-to-t from-black/60 to-transparent p-2 pt-6">
                {photo.folder_ids.map((fid) => {
                  const folder = folders.find((f) => f.id === fid)
                  if (!folder) return null
                  return (
                    <span
                      key={fid}
                      className="flex items-center gap-1 rounded-full border border-white/40 bg-white/20 px-2 py-0.5 text-[10.5px] text-white"
                    >
                      {folder.title}
                      <button
                        type="button"
                        onClick={() => toggleFolderOnPhoto(photo, fid)}
                        className="opacity-70 hover:opacity-100"
                        aria-label={`Scoate din ${folder.title}`}
                      >
                        ×
                      </button>
                    </span>
                  )
                })}

                <div className="relative" data-folder-picker>
                  <button
                    type="button"
                    onClick={() => setOpenPickerFor(openPickerFor === photo.id ? null : photo.id)}
                    className="flex h-5 w-5 items-center justify-center rounded-full border border-dashed border-white/60 text-white/85 hover:bg-white/10"
                    aria-label="Adaugă în folder"
                  >
                    +
                  </button>
                  {openPickerFor === photo.id && (
                    <div className="absolute bottom-7 left-0 z-10 w-40 overflow-hidden rounded-md border border-border bg-surface py-1 shadow-lg">
                      {folders
                        .filter((f) => !photo.folder_ids.includes(f.id))
                        .map((f) => (
                          <button
                            key={f.id}
                            type="button"
                            onClick={() => toggleFolderOnPhoto(photo, f.id)}
                            className="block w-full px-3 py-1.5 text-left text-[12.5px] text-ink hover:bg-bg"
                          >
                            {f.title}
                          </button>
                        ))}
                      {folders.length === 0 && (
                        <div className="px-3 py-1.5 text-[12px] text-muted">Niciun folder creat încă</div>
                      )}
                      {folders.length > 0 && folders.every((f) => photo.folder_ids.includes(f.id)) && (
                        <div className="px-3 py-1.5 text-[12px] text-muted">Deja în toate folderele</div>
                      )}
                    </div>
                  )}
                </div>
              </div>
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
      </div>
    </div>
  )
}
