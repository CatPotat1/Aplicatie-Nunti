import { Link } from 'react-router-dom'
import { useAuth } from './AuthContext'

export default function AdminTopBar({ label, title, actions }) {
  const { logout } = useAuth()

  return (
    <div className="mb-9 flex items-end justify-between gap-4">
      <div>
        <p className="mb-1.5 text-xs tracking-[0.14em] text-muted uppercase">{label}</p>
        <h1 className="font-serif text-3xl font-medium text-ink">{title}</h1>
      </div>
      <div className="flex items-center gap-4">
        {actions}
        <Link to="/studio/nunti" className="text-sm text-muted hover:text-ink">
          Nunți
        </Link>
        <button type="button" onClick={logout} className="text-sm text-muted hover:text-ink">
          Ieși din cont
        </button>
      </div>
    </div>
  )
}
