import { NavLink } from 'react-router-dom'

const linkClass = ({ isActive }) =>
  `pb-1.5 text-sm border-b-[1.5px] ${
    isActive ? 'border-gold-light text-ink' : 'border-transparent text-muted hover:text-ink'
  }`

export default function WeddingSubNav({ weddingId, slug }) {
  return (
    <div className="mb-8 flex items-center gap-6 border-b border-border">
      <NavLink to={`/studio/nunti/${weddingId}`} end className={linkClass}>
        Detalii
      </NavLink>
      <NavLink to={`/studio/nunti/${weddingId}/persoane`} className={linkClass}>
        Persoane
      </NavLink>
      <NavLink to={`/studio/nunti/${weddingId}/foldere`} className={linkClass}>
        Foldere
      </NavLink>
      {slug && (
        <a
          href={`/nunta/${slug}`}
          target="_blank"
          rel="noreferrer"
          className="ml-auto pb-1.5 text-sm text-gold hover:underline"
        >
          Vezi pagina publică ↗
        </a>
      )}
    </div>
  )
}
