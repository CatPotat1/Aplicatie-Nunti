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

  async function handleDragEnd(event) {
    const { active, over } = event
    if (!over || active.id === over.id) return

    const oldIndex = people.findIndex((p) => p.id === active.id)
    const newIndex = people.findIndex((p) => p.id === over.id)
    const reordered = arrayMove(people, oldIndex, newIndex)
    setPeople(reordered)

    try {
      await api.patch(`/api/admin/weddings/${id}/people/reorder/`, {
        order: reordered.map((p) => p.id),
      })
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
    <div className="min-h-screen bg-bg px-8 py-11 font-sans text-ink md:px-14">
      <div className="mx-auto max-w-5xl">
        <AdminTopBar
          label={`Persoane · ${wedding?.title || ''}`}
          title="Persoane detectate"
          actions={<span className="text-[13px] text-muted">Trage pentru a reordona</span>}
        />
        {wedding && <WeddingSubNav weddingId={id} slug={wedding.slug} />}

        {error && <p className="mb-4 text-sm text-red-700">{error}</p>}

        <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={handleDragEnd}>
          <SortableContext items={people.map((p) => p.id)} strategy={rectSortingStrategy}>
            <div className="grid grid-cols-3 gap-y-7 gap-x-5 sm:grid-cols-4 md:grid-cols-6">
              {people.map((person) => (
                <PersonTile key={person.id} person={person} onDelete={handleDelete} />
              ))}

              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="flex flex-col items-center gap-2.5"
              >
                <div className="flex aspect-square w-full items-center justify-center rounded-full border-[1.5px] border-dashed border-gold-light bg-surface">
                  <svg width="22" height="22" viewBox="0 0 24 24" fill="none">
                    <path d="M12 5v14M5 12h14" stroke="oklch(40% 0.06 75)" strokeWidth="1.6" strokeLinecap="round" />
                  </svg>
                </div>
                <div className="text-[12.5px] text-gold">Adaugă persoană</div>
              </button>
            </div>
          </SortableContext>
        </DndContext>

        <input ref={fileInputRef} type="file" accept="image/*" hidden onChange={handleAddManual} />
      </div>
    </div>
  )
}
