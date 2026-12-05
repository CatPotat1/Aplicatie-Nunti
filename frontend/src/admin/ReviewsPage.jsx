import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { api } from '../lib/api'
import AdminTopBar from './AdminTopBar'
import WeddingSubNav from './WeddingSubNav'

function formatDate(iso) {
  return new Date(iso).toLocaleDateString('ro-RO', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export default function ReviewsPage() {
  const { id } = useParams()
  const [wedding, setWedding] = useState(null)
  const [reviews, setReviews] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api.get(`/api/admin/weddings/${id}/`).then(setWedding).catch((err) => setError(err.message))
    api
      .get(`/api/admin/weddings/${id}/reviews/`)
      .then(setReviews)
      .catch((err) => setError(err.message))
  }, [id])

  async function handleDelete(review) {
    if (!confirm(`Ștergi recenzia lăsată de ${review.author_name}?`)) return
    setError('')
    try {
      await api.del(`/api/admin/reviews/${review.id}/`)
      setReviews((prev) => prev.filter((r) => r.id !== review.id))
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div className="min-h-screen bg-bg px-4 py-8 font-sans text-ink sm:px-8 md:px-14 md:py-11">
      <div className="mx-auto max-w-3xl">
        <AdminTopBar
          label={`Recenzii · ${wedding?.title || ''}`}
          title={reviews?.length ? `${reviews.length} recenzii` : 'Recenzii'}
        />
        {wedding && <WeddingSubNav weddingId={id} slug={wedding.slug} />}

        {error && <p className="mb-4 text-sm text-danger">{error}</p>}
        {!reviews && !error && <p className="text-sm text-muted">Se încarcă...</p>}

        {reviews?.length === 0 && (
          <p className="text-sm text-muted">
            Nicio recenzie încă. Invitații le pot lăsa din butonul „Recenzie” de pe pagina publică.
          </p>
        )}

        <div className="flex flex-col gap-4">
          {reviews?.map((review) => (
            <div key={review.id} className="rounded-lg border border-border bg-surface p-5">
              <div className="flex flex-wrap items-baseline justify-between gap-3">
                <div>
                  <span className="text-sm text-ink">{review.author_name}</span>
                  {review.social_url && (
                    <a
                      href={review.social_url}
                      target="_blank"
                      rel="noreferrer noopener"
                      className="ml-3 text-[12.5px] text-gold hover:underline"
                    >
                      {review.social_url.replace(/^https?:\/\//, '')}
                    </a>
                  )}
                </div>
                <div className="flex items-center gap-4">
                  <span className="text-[12.5px] text-muted">{formatDate(review.created_at)}</span>
                  <button
                    type="button"
                    onClick={() => handleDelete(review)}
                    className="text-[12.5px] text-danger hover:underline"
                  >
                    Șterge
                  </button>
                </div>
              </div>
              <p className="mt-3 text-sm whitespace-pre-line text-ink/85">{review.body}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
