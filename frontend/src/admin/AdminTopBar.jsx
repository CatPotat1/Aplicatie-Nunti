import { Link } from 'react-router-dom'
import { useAuth } from './AuthContext'
import { ThemeToggle } from './ThemeContext'

export default function AdminTopBar({ label, title, actions }) {
  const { user, logout } = useAuth()

  // Photographers work in the same panel, so the generic eyebrow can't be
  // "Panou admin" for them. Pages with their own context line (a gallery name)
  // pass `label` and override this.
  const eyebrow = label ?? (user?.role === 'superadmin' ? 'Panou admin' : 'Panou fotograf')

  return (
    // Stacks on phones: the account links alone are wider than a phone screen,
    // so keeping them on the title's row is what pushed the whole page sideways.
    <div className="mb-7 flex flex-col gap-4 md:mb-9 md:flex-row md:items-end md:justify-between">
      <div className="min-w-0">
        <p className="mb-1.5 text-xs tracking-[0.14em] text-muted uppercase">{eyebrow}</p>
        <h1 className="font-serif text-2xl font-medium break-words text-ink md:text-3xl">{title}</h1>
      </div>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        {actions}
        <Link to="/studio/nunti" className="text-sm text-muted hover:text-ink">
          Nunți
        </Link>
        {user?.role === 'superadmin' ? (
          <Link to="/studio/fotografi" className="text-sm text-muted hover:text-ink">
            Fotografi
          </Link>
        ) : (
          <Link to="/studio/plata" className="text-sm text-muted hover:text-ink">
            Plată
          </Link>
        )}
        <Link to="/studio/cont" className="text-sm text-muted hover:text-ink">
          Contul meu
        </Link>
        <button type="button" onClick={logout} className="text-sm text-muted hover:text-ink">
          Ieși din cont
        </button>
        <ThemeToggle />
      </div>
    </div>
  )
}
