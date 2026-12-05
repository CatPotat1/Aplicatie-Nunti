import { useEffect, useRef, useState } from 'react'
import { useParams } from 'react-router-dom'
import { DndContext, closestCenter, PointerSensor, useSensor, useSensors } from '@dnd-kit/core'
import { SortableContext, arrayMove, rectSortingStrategy } from '@dnd-kit/sortable'
import { api } from '../lib/api'
import AdminTopBar from './AdminTopBar'
import WeddingSubNav from './WeddingSubNav'
import PersonTile from './PersonTile'

export default function PeopleManagerPage() {
  const { id } = useParams()
  const [wedding, setWedding] = useState(null)
  const [people, setPeople] = useState([])
  const [error, setError] = useState('')
  const [showHidden, setShowHidden] = useState(false)
  const fileInputRef = useRef(null)
  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 6 } }))

  useEffect(() => {
    api.get(`/api/admin/weddings/${id}/`).then(setWedding)
    loadPeople()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id])

  function loadPeople() {
    api
      .get(`/api/admin/weddings/${id}/people/`)
      .then(setPeople)
      .catch((err) => setError(err.message))
  }

  const isPublic = (p) =>
    p.visibility === 'shown' || (p.visibility === 'auto' && !p.auto_hidden)
  const visible = people.filter(isPublic)
  const hidden = people.filter((p) => !isPublic(p))

  async function handleDragEnd(event) {
    const { active, over } = event
    if (!over || active.id === over.id) return

    const oldIndex = visible.findIndex((p) => p.id === active.id)
    const newIndex = visible.findIndex((p) => p.id === over.id)
    if (oldIndex < 0 || newIndex < 0) return

    const reordered = arrayMove(visible, oldIndex, newIndex)
    // The backend expects every person in the wedding, so the hidden ones are
    // appended after the visible order the photographer just chose.
    const fullOrder = [...reordered, ...hidden].map((p) => p.id)
    setPeople([...reordered, ...hidden])

    try {
      await api.patch(`/api/admin/weddings/${id}/people/reorder/`, { order: fullOrder })
    } catch (err) {
      setError(err.message)
      loadPeople()
    }
  }

  async function handleDelete(personId) {
    if (!confirm('Ștergi această persoană din galerie? Pozele nu vor fi șterse.')) return
    await api.del(`/api/admin/people/${personId}/`)
    setPeople((prev) => prev.filter((p) => p.id !== personId))
  }

  async function handleUnhide(personId) {
    try {
      // 'shown' overrides the pipeline's judgement permanently — a later
      // quality pass recomputes auto_hidden but must not undo this choice.
      const updated = await api.patch(`/api/admin/people/${personId}/`, { visibility: 'shown' })
      setPeople((prev) => prev.map((p) => (p.id === personId ? updated : p)))
    } catch (err) {
      setError(err.message)
    }
  }

  async function handleAddManual(e) {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    const fd = new FormData()
    fd.append('image', file)
    setError('')
    try {
      const created = await api.post(`/api/admin/weddings/${id}/people/manual/`, fd, { isFormData: true })
      setPeople((prev) => [...prev, created])
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div className="min-h-screen bg-bg px-4 py-8 font-sans text-ink sm:px-8 md:px-14 md:py-11">
      <div className="mx-auto max-w-5xl">
        <AdminTopBar
          label={`Persoane · ${wedding?.title || ''}`}
          title="Persoane detectate"
          actions={<span className="text-[13px] text-muted">Trage pentru a reordona</span>}
        />
        {wedding && <WeddingSubNav weddingId={id} slug={wedding.slug} />}

        {error && <p className="mb-4 text-sm text-danger">{error}</p>}

        <p className="mb-4 text-[12.5px] text-muted">
          Apasă pe o persoană ca să vezi toate pozele în care apare și să corectezi asocierile.
        </p>

        <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={handleDragEnd}>
          <SortableContext items={visible.map((p) => p.id)} strategy={rectSortingStrategy}>
            <div className="grid grid-cols-3 gap-y-7 gap-x-5 sm:grid-cols-4 md:grid-cols-6">
              {visible.map((person) => (
                <PersonTile
                  key={person.id}
                  person={person}
                  weddingId={id}
                  onDelete={handleDelete}
                />
              ))}

              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="flex flex-col items-center gap-2.5"
              >
                <div className="flex aspect-square w-full items-center justify-center rounded-full border-[1.5px] border-dashed border-gold-light bg-surface">
                  <svg width="22" height="22" viewBox="0 0 24 24" fill="none">
                    <path d="M12 5v14M5 12h14" stroke="var(--color-gold)" strokeWidth="1.6" strokeLinecap="round" />
                  </svg>
                </div>
                <div className="text-[12.5px] text-gold">Adaugă persoană</div>
              </button>
            </div>
          </SortableContext>
        </DndContext>

        {hidden.length > 0 && (
          <div className="mt-12 border-t border-border pt-8">
            <button
              type="button"
              onClick={() => setShowHidden((v) => !v)}
              className="flex items-center gap-2 text-sm text-ink"
            >
              <span className="font-medium">Persoane ascunse automat ({hidden.length})</span>
              <span className="text-muted">{showHidden ? '▲' : '▼'}</span>
            </button>
            <p className="mt-1.5 max-w-2xl text-[12.5px] text-muted">
              Apar în prea puține poze sau cea mai bună față a lor e prea neclară, din profil ori
              tăiată de marginea cadrului — de obicei sunt persoane din fundal, nu invitați. Nu sunt
              vizibile pe pagina publică; le poți readuce oricând.
            </p>

            {showHidden && (
              <div className="mt-6 grid grid-cols-3 gap-y-7 gap-x-5 sm:grid-cols-4 md:grid-cols-6">
                {hidden.map((person) => (
                  <div key={person.id} className="flex flex-col items-center gap-2">
                    <div
                      className="aspect-square w-full rounded-full bg-cover bg-center opacity-60"
                      style={{
                        backgroundImage: `url(${person.cover_image_url})`,
                        backgroundColor: 'var(--color-border)',
                      }}
                    />
                    <div className="text-center text-[12px] text-muted">{person.photos_count} poze</div>
                    <button
                      type="button"
                      onClick={() => handleUnhide(person.id)}
                      className="text-[12px] text-gold hover:underline"
                    >
                      Afișează
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        <input ref={fileInputRef} type="file" accept="image/*" hidden onChange={handleAddManual} />
      </div>
    </div>
  )
}
