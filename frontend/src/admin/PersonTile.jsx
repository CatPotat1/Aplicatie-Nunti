import { Link } from 'react-router-dom'
import { useSortable } from '@dnd-kit/sortable'
import { CSS } from '@dnd-kit/utilities'

export default function PersonTile({ person, weddingId, onDelete }) {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({
    id: person.id,
  })

  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
    opacity: isDragging ? 0.5 : 1,
  }

  const hidden =
    person.visibility === 'hidden' || (person.visibility === 'auto' && person.auto_hidden)

  return (
    <div ref={setNodeRef} style={style} className="group flex flex-col items-center gap-2.5">
      <div className="relative w-full">
        <Link
          to={`/studio/nunti/${weddingId}/persoane/${person.id}`}
          className="block"
          aria-label={`Vezi pozele cu ${person.name || 'această persoană'}`}
        >
          <div
            className={`aspect-square w-full rounded-full bg-cover bg-center transition-transform hover:scale-[1.03] ${
              hidden ? 'opacity-45' : ''
            }`}
            style={{
              backgroundImage: `url(${person.cover_image_url})`,
              backgroundColor: 'var(--color-border)',
            }}
          />
        </Link>
        <button
          type="button"
          {...attributes}
          {...listeners}
          className="absolute top-0.5 left-0.5 flex h-5 w-5 cursor-grab items-center justify-center rounded-full bg-white/90 shadow active:cursor-grabbing"
          aria-label="Trage pentru a reordona"
        >
          <svg width="10" height="10" viewBox="0 0 24 24" fill="none">
            <circle cx="8" cy="6" r="1.6" fill="oklch(45% 0.02 60)" />
            <circle cx="16" cy="6" r="1.6" fill="oklch(45% 0.02 60)" />
            <circle cx="8" cy="12" r="1.6" fill="oklch(45% 0.02 60)" />
            <circle cx="16" cy="12" r="1.6" fill="oklch(45% 0.02 60)" />
            <circle cx="8" cy="18" r="1.6" fill="oklch(45% 0.02 60)" />
            <circle cx="16" cy="18" r="1.6" fill="oklch(45% 0.02 60)" />
          </svg>
        </button>
        <button
          type="button"
          onClick={() => onDelete(person.id)}
          className="absolute top-0.5 right-0.5 flex h-5 w-5 items-center justify-center rounded-full bg-ink opacity-0 transition-opacity group-hover:opacity-100"
          aria-label="Șterge persoana"
        >
          <svg width="9" height="9" viewBox="0 0 24 24" fill="none">
            <path d="M5 5l14 14M19 5L5 19" stroke="var(--color-on-ink)" strokeWidth="2.4" strokeLinecap="round" />
          </svg>
        </button>
      </div>
      <div className="text-center text-[12.5px] leading-tight text-ink/80">
        {person.name && <div className="truncate font-medium">{person.name}</div>}
        <div>{person.photos_count} poze</div>
      </div>
    </div>
  )
}
