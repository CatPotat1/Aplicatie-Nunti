import { Link, Navigate, useLocation } from 'react-router-dom'
import { daysUntil, formatDate, plural } from '../lib/format'
import AdminTopBar from './AdminTopBar'
import { useAuth } from './AuthContext'

/**
 * Wraps the "new gallery" route. A photographer who has nothing left to spend
 * is sent to the payment page instead of a form that would fail on submit —
 * the server refuses with 402 either way, this only saves them from filling it
 * in first.
 */
export function RequireWeddingAllowance({ children }) {
  const { user } = useAuth()
  const location = useLocation()

  if (user && user.billing && !user.billing.can_create_wedding) {
    return <Navigate to="/studio/plata" state={{ from: location, blocked: true }} replace />
  }
  return children
}

/**
 * The one number the photographer came here for. Big enough to read from the
 * doorway — how many galleries are left is the whole question this page
 * answers, and it was getting lost inside a paragraph.
 *
 * Digits only: a word at this size overflows a phone before it says anything.
 */
function CountHeadline({ count, unit }) {
  return (
    <div className="mt-3 flex flex-wrap items-baseline gap-x-4 gap-y-1">
      <span className="font-serif text-6xl leading-[0.85] text-ink md:text-7xl">{count}</span>
      <span className="font-serif text-xl text-ink md:text-2xl">{unit}</span>
    </div>
  )
}

function StatusCard({ billing }) {
  const { status, wedding_credits: credits, subscription_until: until } = billing

  if (status === 'subscription') {
    const left = daysUntil(until)
    const endingSoon = left !== null && left <= 14
    return (
      <div
        className={`rounded-lg border p-6 ${
          endingSoon ? 'border-gold/60 bg-gold/5' : 'border-border bg-surface'
        }`}
      >
        <p className="text-xs tracking-[0.14em] text-muted uppercase">Abonament activ</p>
        <p className="mt-3 font-serif text-3xl text-ink md:text-4xl">
          Nunți nelimitate
        </p>
        <p className="mt-1 font-serif text-xl text-ink">până la {formatDate(until)}</p>
        <p className="mt-4 text-sm text-muted">
          {left === 0
            ? 'Astăzi e ultima zi. Poți crea nunți nelimitate până diseară.'
            : `Mai ai ${plural(left, 'zi', 'zile')}. Până atunci poți crea oricâte nunți.`}
        </p>
        {endingSoon && (
          <p className="mt-3 text-sm text-ink">
            Abonamentul se apropie de final — scrie administratorului ca să-l prelungească.
          </p>
        )}
      </div>
    )
  }

  if (status === 'per_wedding') {
    return (
      <div className="rounded-lg border border-border bg-surface p-6">
        <p className="text-xs tracking-[0.14em] text-muted uppercase">Plată per nuntă</p>
        <CountHeadline
          count={credits}
          unit={credits === 1 ? 'nuntă disponibilă' : 'nunți disponibile'}
        />
        <p className="mt-4 text-sm text-muted">
          Fiecare nuntă nouă consumă una. Nunțile deja create rămân ale tale, cu tot ce conțin.
        </p>
      </div>
    )
  }

  // Unpaid — either never paid, or the subscription has lapsed.
  const lapsed = Boolean(until)
  return (
    <div className="rounded-lg border border-gold/60 bg-gold/5 p-6">
      <p className="text-xs tracking-[0.14em] text-muted uppercase">
        {lapsed ? 'Abonament expirat' : 'Fără acces'}
      </p>
      <CountHeadline count={0} unit="nunți disponibile" />
      <p className="mt-4 text-sm text-muted">
        {lapsed
          ? `Abonamentul tău a expirat la ${formatDate(until)} și nu mai ai nunți plătite.`
          : 'Contul tău nu are nicio nuntă plătită și niciun abonament activ.'}{' '}
        Nunțile pe care le-ai creat deja rămân online și le poți edita în continuare — se oprește
        doar crearea de nunți noi.
      </p>
    </div>
  )
}

function PlanCard({ title, lead, points }) {
  return (
    <div className="flex flex-col rounded-lg border border-border bg-surface p-6">
      <h2 className="font-serif text-xl">{title}</h2>
      <p className="mt-2 text-sm text-muted">{lead}</p>
      <ul className="mt-4 flex flex-col gap-2 text-[13.5px] text-ink">
        {points.map((point) => (
          <li key={point} className="flex gap-2.5">
            <span className="mt-[7px] h-1 w-1 shrink-0 rounded-full bg-gold" />
            <span>{point}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}

export default function BillingPage() {
  const { user } = useAuth()
  const location = useLocation()
  const billing = user?.billing
  const blocked = location.state?.blocked

  if (!billing) return null

  // The administrator has no allowance to look at — send them to the panel
  // where they hand allowances out instead.
  if (billing.status === 'superadmin') {
    return <Navigate to="/studio/fotografi" replace />
  }

  const contact = billing.contact_email

  return (
    <div className="min-h-screen bg-bg px-4 py-8 font-sans text-ink sm:px-8 md:px-14 md:py-11">
      <div className="mx-auto max-w-3xl">
        <AdminTopBar title="Plată și acces" />

        {blocked && (
          <p className="mb-6 rounded-md border border-gold/60 bg-gold/5 px-4 py-3 text-sm">
            Ca să creezi o nuntă nouă e nevoie de o plată activă.
          </p>
        )}

        <StatusCard billing={billing} />

        <h2 className="mt-10 mb-1 font-serif text-xl">Cum plătești</h2>
        <p className="mb-5 text-sm text-muted">
          Două variante — alegi în funcție de câte nunți ai de livrat.
        </p>

        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
          <PlanCard
            title="Per nuntă"
            lead="Plătești o singură dată, pentru o singură galerie."
            points={[
              'Potrivit dacă livrezi câteva nunți pe an.',
              'Fiecare plată îți adaugă o nuntă disponibilă în cont.',
              'Nunțile plătite nu expiră — le folosești când vrei.',
            ]}
          />
          <PlanCard
            title="Abonament"
            lead="Plătești pe lună sau pe an și creezi câte nunți vrei."
            points={[
              'Potrivit dacă lucrezi constant, în sezon.',
              'Nunți nelimitate cât timp abonamentul e activ.',
              'Când expiră, galeriile create rămân online.',
            ]}
          />
        </div>

        <div className="mt-8 rounded-lg border border-border bg-surface p-6">
          <h2 className="font-serif text-lg">Cum activezi</h2>
          <p className="mt-2 text-sm text-muted">
            Plata se face direct cu administratorul platformei, iar accesul îți e activat în cont
            imediat ce plata ajunge. Nu e nevoie să introduci card aici.
          </p>
          {contact ? (
            <a
              href={`mailto:${contact}?subject=${encodeURIComponent(
                'Activare acces galerii',
              )}&body=${encodeURIComponent(
                `Bună,\n\nAș vrea să activez accesul pentru contul ${user.email}.\n\nMulțumesc!`,
              )}`}
              className="mt-4 inline-block rounded-md bg-ink px-5 py-3 text-sm text-on-ink hover:opacity-90"
            >
              Scrie-i administratorului
            </a>
          ) : (
            <p className="mt-4 text-sm text-ink">
              Contactează administratorul platformei ca să-ți activeze accesul.
            </p>
          )}
        </div>

        <Link to="/studio/nunti" className="mt-8 inline-block text-sm text-muted hover:text-ink">
          ← Înapoi la nunți
        </Link>
      </div>
    </div>
  )
}
