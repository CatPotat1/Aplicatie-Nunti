import { useSortable } from '@dnd-kit/sortable'
import { CSS } from '@dnd-kit/utilities'

export default function FolderPhotoTile({ photo, onRemove }) {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({
    id: photo.id,
  })

  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
    opacity: isDragging ? 0.5 : 1,
  }

  return (
    <div
      ref={setNodeRef}
      style={style}
      {...attributes}
      {...listeners}
      className="group relative aspect-square cursor-grab overflow-hidden rounded-lg bg-border active:cursor-grabbing"
    >
      <img src={photo.thumbnail_url} alt="" className="h-full w-full object-cover" loading="lazy" />

      {photo.processing_status === 'pending' && (
        <div className="absolute inset-0 flex items-center justify-center bg-black/35">
          <div className="h-5 w-5 animate-spin rounded-full border-2 border-white/40 border-t-white" />
        </div>
      )}

      <button
        type="button"
        onPointerDown={(e) => e.stopPropagation()}
        onClick={(e) => {
          e.stopPropagation()
          onRemove(photo.id)
        }}
        className="absolute top-1.5 right-1.5 flex h-6 w-6 items-center justify-center rounded-full bg-black/60 text-white opacity-0 transition-opacity group-hover:opacity-100"
        aria-label="Scoate din folder"
      >
        <svg width="10" height="10" viewBox="0 0 24 24" fill="none">
          <path d="M5 5l14 14M19 5L5 19" stroke="#fff" strokeWidth="2.4" strokeLinecap="round" />
        </svg>
      </button>
    </div>
  )
}
