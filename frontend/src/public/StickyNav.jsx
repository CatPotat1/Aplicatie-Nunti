export default function StickyNav({ folders, activeTab, onTabChange, onShare, downloadUrl }) {
  return (
    <div className="sticky top-0 z-20 flex items-center justify-between gap-4 border-b border-border bg-surface px-5 py-4">
      <div className="flex gap-5 overflow-x-auto">
        <button
          type="button"
          onClick={() => onTabChange('persoane')}
          className={`shrink-0 pb-1.5 text-sm whitespace-nowrap ${
            activeTab === 'persoane' ? 'border-b-[1.5px] border-gold-light text-ink' : 'text-muted'
          }`}
        >
          Persoane
        </button>
        {folders.map((f) => (
          <button
            key={f.id}
            type="button"
            onClick={() => onTabChange(f.id)}
            className={`shrink-0 pb-1.5 text-sm whitespace-nowrap ${
              activeTab === f.id ? 'border-b-[1.5px] border-gold-light text-ink' : 'text-muted'
            }`}
          >
            {f.title}
          </button>
        ))}
      </div>

      <div className="flex shrink-0 items-center gap-4">
        {downloadUrl && (
          <a href={downloadUrl} aria-label="Descarcă pozele ca ZIP" className="text-ink" download>
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none">
              <path d="M12 4v11M12 15l-4-4M12 15l4-4" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" />
              <path d="M5 17v2a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-2" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
            </svg>
          </a>
        )}
        <button type="button" onClick={onShare} aria-label="Distribuie pagina" className="text-ink">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none">
            <path
              d="M17 8a3 3 0 1 0-2.83-4H14a3 3 0 0 0 .16 2.1L8.9 9.09a3 3 0 1 0 0 5.82l5.25 3.09A3 3 0 1 0 17 16a2.98 2.98 0 0 0-2.16.92L9.6 13.83a3 3 0 0 0 0-3.66l5.24-3.09c.55.57 1.32.92 2.16.92Z"
              stroke="currentColor"
              strokeWidth="1.3"
            />
          </svg>
        </button>
      </div>
    </div>
  )
}
