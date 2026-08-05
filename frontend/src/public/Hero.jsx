function formatWeddingDate(iso) {
  if (!iso) return ''
  return new Date(iso).toLocaleDateString('ro-RO', { day: 'numeric', month: 'long', year: 'numeric' }).toUpperCase()
}

export default function Hero({ wedding }) {
  return (
    <div className="relative flex min-h-[100svh] flex-col justify-end overflow-hidden">
      <div
        className="absolute inset-0 bg-cover bg-center"
        style={{
          backgroundImage: wedding.cover_photo_url ? `url(${wedding.cover_photo_url})` : undefined,
          backgroundColor: 'var(--color-ink)',
        }}
      />
      <div
        className="absolute inset-0"
        style={{
          background: 'linear-gradient(180deg, rgba(0,0,0,0.05) 0%, rgba(0,0,0,0.15) 55%, rgba(0,0,0,0.55) 100%)',
        }}
      />

      <div className="relative z-10 px-7 pb-10 text-center text-white">
        {wedding.wedding_date && (
          <div className="mb-2.5 text-xs tracking-[0.14em] text-white/75">{formatWeddingDate(wedding.wedding_date)}</div>
        )}
        <h1 className="font-serif text-4xl leading-tight font-medium italic sm:text-6xl">{wedding.title}</h1>
        {wedding.photographer_name && (
          <div className="mt-4 text-[13px] text-white/85">
            Fotograf {wedding.photographer_name}
            {wedding.photographer_url && (
              <>
                {' '}
                &nbsp;|&nbsp;{' '}
                <a
                  href={wedding.photographer_url}
                  target="_blank"
                  rel="noreferrer"
                  className="underline underline-offset-3"
                >
                  {wedding.photographer_url.replace(/^https?:\/\//, '')}
                </a>
              </>
            )}
          </div>
        )}
      </div>

      <div className="relative z-10 mb-7 flex justify-center">
        <svg width="20" height="20" viewBox="0 0 20 20" fill="none">
          <path d="M4 8L10 14L16 8" stroke="rgba(255,255,255,0.8)" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </div>
    </div>
  )
}
