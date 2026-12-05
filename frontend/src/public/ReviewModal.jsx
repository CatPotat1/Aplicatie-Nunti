import { useEffect, useState } from 'react'
import { api } from '../lib/api'

const MIN_BODY = 10

const draftKey = (slug) => `review-draft:${slug}`

function readDraft(slug) {
  try {
    const raw = sessionStorage.getItem(draftKey(slug))
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

export default function ReviewModal({ slug, onClose }) {
  // Closing the modal by accident shouldn't cost someone the review they were
  // halfway through writing, so the draft survives until it's actually sent.
  // sessionStorage rather than localStorage: it's scoped to this tab and clears
  // itself when the guest leaves, so an old draft never resurfaces days later.
  const [form, setForm] = useState(
    () => readDraft(slug) || { author_name: '', social_url: '', body: '' },
  )
  const [error, setError] = useState('')
  const [sent, setSent] = useState(false)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (sent) return
    try {
      sessionStorage.setItem(draftKey(slug), JSON.stringify(form))
    } catch {
      /* private mode — the form still works, it just won't be remembered */
    }
  }, [form, slug, sent])

  function updateField(key, value) {
    setForm((current) => ({ ...current, [key]: value }))
  }

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')
    setSaving(true)
    try {
      await api.post(`/api/public/weddings/${slug}/reviews/`, form)
      setSent(true)
      // Sent for real — the draft has done its job.
      try {
        sessionStorage.removeItem(draftKey(slug))
      } catch {
        /* nothing to clean up */
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  const field =
    'w-full rounded-lg border border-border bg-surface px-4 py-3 text-sm text-ink outline-none focus:border-gold'

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 px-5" onClick={onClose}>
      <div
        className="relative w-full max-w-md rounded-2xl bg-surface p-8"
        onClick={(e) => e.stopPropagation()}
      >
        <button
          type="button"
          onClick={onClose}
          aria-label="Închide"
          className="absolute top-5 right-5 text-muted hover:text-ink"
        >
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none">
            <path d="M5 5l14 14M19 5L5 19" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
          </svg>
        </button>

        {sent ? (
          <div className="py-6 text-center">
            <p className="font-serif text-2xl text-ink">Mulțumim!</p>
            <p className="mt-2 text-sm text-muted">Mesajul tău a ajuns la fotograf.</p>
            <button
              type="button"
              onClick={onClose}
              className="mt-6 rounded-lg bg-ink px-6 py-2.5 text-sm text-white"
            >
              Închide
            </button>
          </div>
        ) : (
          <>
            <h2 className="text-center font-serif text-2xl text-ink">Lasă o recenzie</h2>
            <p className="mt-1.5 mb-6 text-center text-sm text-muted">
              Spune-i fotografului cum ți s-a părut.
            </p>

            <form onSubmit={handleSubmit} className="flex flex-col gap-3.5">
              <input
                required
                autoFocus
                placeholder="Numele tău"
                value={form.author_name}
                onChange={(e) => updateField('author_name', e.target.value)}
                className={field}
              />
              <input
                placeholder="Link social media (opțional)"
                value={form.social_url}
                onChange={(e) => updateField('social_url', e.target.value)}
                className={field}
              />
              <textarea
                required
                rows={5}
                placeholder="Recenzia ta"
                value={form.body}
                onChange={(e) => updateField('body', e.target.value)}
                className={`${field} resize-none`}
              />
              <p className="text-[12.5px] text-muted">Minim {MIN_BODY} caractere.</p>

              {error && <p className="text-sm text-red-700">{error}</p>}

              <button
                type="submit"
                disabled={saving || form.body.trim().length < MIN_BODY}
                className="mt-2 self-center rounded-lg bg-ink px-10 py-3 text-sm text-white disabled:opacity-50"
              >
                {saving ? 'Se trimite...' : 'Trimite'}
              </button>
            </form>
          </>
        )}
      </div>
    </div>
  )
}
