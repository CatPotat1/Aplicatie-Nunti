import { useEffect, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { api, uploadWithProgress } from '../lib/api'
import AdminTopBar from './AdminTopBar'
import WeddingSubNav from './WeddingSubNav'
import PhotoDropzone from './PhotoDropzone'
import PhotoGrid from './PhotoGrid'
import ProgressBar from './ProgressBar'
import { useAuth } from './AuthContext'

const emptyForm = {
  title: '',
  photographer_name: '',
  photographer_url: '',
  wedding_date: '',
  expires_at: '',
  owner: null,
}

// While photos are still processing (or a zip is still being extracted), the
// admin gets a live counter from two cheap endpoints instead of re-fetching
// the (potentially huge) photo list on every tick — the full list is only
// re-fetched occasionally (every REFRESH_LIST_EVERY_TICKS ticks) so the grid
// still catches up, without hammering the API for weddings with thousands
// of photos.
const POLL_INTERVAL_MS = 3000
const REFRESH_LIST_EVERY_TICKS = 5

export default function WeddingFormPage({ mode }) {
  const { id } = useParams()
  const navigate = useNavigate()
  const isEdit = mode === 'edit'

  const { user, refreshUser } = useAuth()
  const isSuperadmin = user?.role === 'superadmin'
  const [accounts, setAccounts] = useState([])
  const [wedding, setWedding] = useState(null)
  const [form, setForm] = useState(emptyForm)
  const [pendingFiles, setPendingFiles] = useState([])
  const [photos, setPhotos] = useState([])
  const [photoStatus, setPhotoStatus] = useState(null)
  const [zipJobs, setZipJobs] = useState([])
  const [saving, setSaving] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [uploadProgress, setUploadProgress] = useState(null)
  const [error, setError] = useState('')
  const [savedMsg, setSavedMsg] = useState('')
  const pollTimer = useRef(null)
  const pollTick = useRef(0)

  useEffect(() => {
    if (!isEdit) return
    api.get(`/api/admin/weddings/${id}/`).then((data) => {
      setWedding(data)
      setForm({
        title: data.title,
        photographer_name: data.photographer_name,
        photographer_url: data.photographer_url || '',
        wedding_date: data.wedding_date || '',
        expires_at: data.expires_at || '',
        owner: data.owner ?? null,
      })
    })
    loadPhotos()
    startPolling()
    if (isSuperadmin) {
      api.get('/api/auth/photographers/').then(setAccounts).catch(() => {})
    }
    return () => clearTimeout(pollTimer.current)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, isEdit])

  function loadPhotos() {
    return api.get(`/api/admin/weddings/${id}/photos/`).then(setPhotos)
  }

  function startPolling() {
    clearTimeout(pollTimer.current)
    pollTick.current = 0

    async function tick() {
      pollTick.current += 1
      try {
        const [statusRes, jobsRes] = await Promise.all([
          api.get(`/api/admin/weddings/${id}/photos/status/`),
          api.get(`/api/admin/weddings/${id}/zip-imports/`),
        ])
        setPhotoStatus(statusRes)
        setZipJobs(jobsRes)

        const zipActive = jobsRes.some((j) => j.status === 'pending' || j.status === 'processing')
        const stillActive = zipActive || statusRes.pending > 0

        if (!stillActive) {
          await loadPhotos()
          return // nothing left to poll
        }
        if (pollTick.current % REFRESH_LIST_EVERY_TICKS === 0) {
          await loadPhotos()
        }
        pollTimer.current = setTimeout(tick, POLL_INTERVAL_MS)
      } catch {
        pollTimer.current = setTimeout(tick, POLL_INTERVAL_MS)
      }
    }

    tick()
  }

  function updateField(key, value) {
    setForm((f) => ({ ...f, [key]: value }))
  }

  function addPendingFiles(files) {
    setPendingFiles((prev) => [...prev, ...files])
  }

  function removePendingFile(index) {
    setPendingFiles((prev) => prev.filter((_, i) => i !== index))
  }

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')
    if (!form.title.trim() || !form.photographer_name.trim()) {
      setError('Titlul nunții și numele fotografului sunt obligatorii.')
      return
    }

    setSaving(true)
    try {
      if (!isEdit) {
        const fd = new FormData()
        fd.append('title', form.title)
        fd.append('photographer_name', form.photographer_name)
        if (form.photographer_url) fd.append('photographer_url', form.photographer_url)
        if (form.wedding_date) fd.append('wedding_date', form.wedding_date)
        pendingFiles.forEach((f) => fd.append('images', f))

        setUploading(true)
        setUploadProgress(pendingFiles.length ? 0 : null)
        const created = await uploadWithProgress('/api/admin/weddings/', fd, {
          onProgress: setUploadProgress,
        })
        // A gallery just cost the account one of its available weddings, so
        // the counter in the rest of the panel is now one behind.
        refreshUser()
        navigate(`/studio/nunti/${created.id}`)
      } else {
        await api.patch(`/api/admin/weddings/${id}/`, {
          title: form.title,
          photographer_name: form.photographer_name,
          photographer_url: form.photographer_url,
          wedding_date: form.wedding_date || null,
          // Only the owner may reassign a gallery, so photographers never send it.
          ...(isSuperadmin ? { owner: form.owner, expires_at: form.expires_at || null } : {}),
        })
        setSavedMsg('Salvat.')
        setTimeout(() => setSavedMsg(''), 2000)
      }
    } catch (err) {
      // 402: the allowance ran out between opening the form and submitting it
      // (another tab, or an expiry). The paywall page explains it far better
      // than an error line above a form they can no longer submit.
      if (err.status === 402) {
        await refreshUser()
        navigate('/studio/plata', { state: { blocked: true } })
        return
      }
      setError(err.message)
    } finally {
      setSaving(false)
      setUploading(false)
      setUploadProgress(null)
    }
  }

  async function handleAddPhotos(files) {
    if (!isEdit) return
    setUploading(true)
    setUploadProgress(0)
    setError('')
    try {
      const fd = new FormData()
      files.forEach((f) => fd.append('images', f))
      await uploadWithProgress(`/api/admin/weddings/${id}/photos/`, fd, { onProgress: setUploadProgress })
      await loadPhotos()
      startPolling()
    } catch (err) {
      setError(err.message)
    } finally {
      setUploading(false)
      setUploadProgress(null)
    }
  }

  async function handleDeleteWedding() {
    const expected = wedding?.title || ''
    const typed = prompt(
      `Ștergi definitiv galeria „${expected}”?

Se pierd toate pozele, persoanele și folderele — nu se poate anula.
Scrie titlul galeriei ca să confirmi:`,
    )
    if (typed === null) return
    if (typed.trim() !== expected.trim()) {
      setError('Titlul nu corespunde — galeria nu a fost ștearsă.')
      return
    }
    try {
      await api.del(`/api/admin/weddings/${id}/`)
      navigate('/studio/nunti')
    } catch (err) {
      setError(err.message)
    }
  }

  async function handleSetCover(photoId) {
    const updated = await api.patch(`/api/admin/weddings/${id}/`, { cover_photo: photoId })
    setWedding(updated)
  }

  const activeZipJobs = zipJobs.filter((j) => j.status === 'pending' || j.status === 'processing')

  return (
    <div className="min-h-screen bg-bg px-4 py-8 font-sans text-ink sm:px-8 md:px-14 md:py-11">
      <div className="mx-auto max-w-4xl">
        <AdminTopBar title={isEdit ? wedding?.title || '...' : 'Nuntă nouă'} />
        {isEdit && wedding && <WeddingSubNav weddingId={id} slug={wedding.slug} />}

        {error && <p className="mb-4 text-sm text-danger">{error}</p>}
        {savedMsg && <p className="mb-4 text-sm text-gold">{savedMsg}</p>}

        <form onSubmit={handleSubmit} className="grid grid-cols-1 gap-14 md:grid-cols-[360px_1fr]">
          <div className="flex flex-col gap-5">
            <label className="flex flex-col gap-2">
              <span className="text-xs text-muted">Titlu nuntă</span>
              <input
                required
                value={form.title}
                onChange={(e) => updateField('title', e.target.value)}
                className="rounded-md border border-border bg-surface px-3.5 py-3 text-sm outline-none focus:border-gold"
              />
            </label>
            <label className="flex flex-col gap-2">
              <span className="text-xs text-muted">Nume fotograf</span>
              <input
                required
                value={form.photographer_name}
                onChange={(e) => updateField('photographer_name', e.target.value)}
                className="rounded-md border border-border bg-surface px-3.5 py-3 text-sm outline-none focus:border-gold"
              />
            </label>
            <label className="flex flex-col gap-2">
              <span className="text-xs text-muted">
                Link site fotograf <span className="opacity-60">(opțional)</span>
              </span>
              <input
                value={form.photographer_url}
                onChange={(e) => updateField('photographer_url', e.target.value)}
                placeholder="https://..."
                className="rounded-md border border-border bg-surface px-3.5 py-3 text-sm outline-none focus:border-gold"
              />
            </label>
            <label className="flex flex-col gap-2">
              <span className="text-xs text-muted">
                Data nunții <span className="opacity-60">(opțional)</span>
              </span>
              <input
                type="date"
                value={form.wedding_date || ''}
                onChange={(e) => updateField('wedding_date', e.target.value)}
                className="rounded-md border border-border bg-surface px-3.5 py-3 text-sm outline-none focus:border-gold"
              />
            </label>
            {isSuperadmin && (
            <label className="flex flex-col gap-2">
              <span className="text-xs text-muted">Galeria expiră la</span>
              <input
                type="date"
                value={form.expires_at || ''}
                onChange={(e) => updateField('expires_at', e.target.value)}
                className="rounded-md border border-border bg-surface px-3.5 py-3 text-sm outline-none focus:border-gold"
              />
              <span className="text-[12px] text-muted">
                După această dată invitații nu mai pot deschide galeria. Pozele rămân salvate — poți
                oricând prelungi sau șterge data. Implicit, un an de la creare.
              </span>
            </label>
            )}

            {isEdit && isSuperadmin && (
              <label className="flex flex-col gap-2">
                <span className="text-xs text-muted">Fotograf responsabil</span>
                <select
                  value={form.owner ?? ''}
                  onChange={(e) => updateField('owner', e.target.value ? Number(e.target.value) : null)}
                  className="rounded-md border border-border bg-surface px-3.5 py-3 text-sm outline-none focus:border-gold"
                >
                  <option value="">— neatribuită (doar tu o vezi) —</option>
                  {accounts.map((account) => (
                    <option key={account.id} value={account.id}>
                      {account.full_name || account.email}
                      {account.role === 'superadmin' ? ' (administrator)' : ''}
                    </option>
                  ))}
                </select>
                <span className="text-[12px] text-muted">
                  Fotograful atribuit vede și editează această galerie din contul lui.
                </span>
              </label>
            )}

            <button
              type="submit"
              disabled={saving}
              className="mt-2 rounded-md bg-ink py-3 text-sm text-on-ink disabled:opacity-60"
            >
              {saving ? 'Se salvează...' : 'Salvează nunta'}
            </button>

            {isEdit && isSuperadmin && (
              <button
                type="button"
                onClick={handleDeleteWedding}
                className="mt-2 rounded-md border border-danger/40 py-2.5 text-sm text-danger hover:bg-danger/5"
              >
                Șterge galeria
              </button>
            )}
          </div>

          <div className="flex flex-col gap-4">
            <span className="text-xs text-muted">Poze nuntă</span>

            <PhotoDropzone
              uploading={uploading}
              onFiles={isEdit ? handleAddPhotos : addPendingFiles}
            />

            {uploading && uploadProgress !== null && (
              <ProgressBar
                progress={uploadProgress}
                label={`Se încarcă... ${Math.round(uploadProgress * 100)}%`}
              />
            )}

            {activeZipJobs.map((job) => (
              <ProgressBar
                key={job.id}
                progress={job.total_images ? job.processed_images / job.total_images : 0}
                label={
                  job.status === 'pending'
                    ? `Se pregătește extragerea „${job.original_filename}”...`
                    : `Se extrage „${job.original_filename}”: ${job.processed_images}${
                        job.total_images ? `/${job.total_images}` : ''
                      } poze`
                }
              />
            ))}

            {isEdit && photoStatus && photoStatus.pending > 0 && activeZipJobs.length === 0 && (
              <ProgressBar
                progress={photoStatus.total ? photoStatus.done / photoStatus.total : 0}
                label={`Se procesează fețele: ${photoStatus.done}/${photoStatus.total} poze`}
              />
            )}

            {!isEdit && pendingFiles.length > 0 && (
              <div className="grid grid-cols-4 gap-3">
                {pendingFiles.map((f, i) => (
                  <div key={i} className="group relative aspect-square overflow-hidden rounded-lg bg-border">
                    <img src={URL.createObjectURL(f)} alt="" className="h-full w-full object-cover" />
                    <button
                      type="button"
                      onClick={() => removePendingFile(i)}
                      className="absolute top-1 right-1 flex h-5 w-5 items-center justify-center rounded-full bg-black/60 text-[11px] text-white opacity-0 group-hover:opacity-100"
                    >
                      ×
                    </button>
                  </div>
                ))}
              </div>
            )}

            {isEdit && (
              <PhotoGrid photos={photos} coverPhotoId={wedding?.cover_photo} onSetCover={handleSetCover} />
            )}
          </div>
        </form>
      </div>
    </div>
  )
}
