import { useEffect, useLayoutEffect, useRef, useState } from 'react'

const ALL_TAB = 'all'
// Below this the bar stacks and the tabs scroll rather than collapsing into a menu.
const COMPACT_BREAKPOINT = 768

function formatExpiry(iso) {
  if (!iso) return ''
  return new Date(iso).toLocaleDateString('ro-RO', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  })
}

/**
 * Tabs are measured after layout and the ones that don't fit move into a
 * "Mai multe" menu. Hiding them with CSS wouldn't do — the overflow menu has
 * to know exactly which folders it's responsible for.
 */
function useOverflowTabs(tabs, activeTab) {
  const containerRef = useRef(null)
  const measureRef = useRef(null)
  const [visibleCount, setVisibleCount] = useState(tabs.length)

  useLayoutEffect(() => {
    const container = containerRef.current
    const measure = measureRef.current
    if (!container || !measure) return

    function recompute() {
      const available = container.clientWidth
      if (available < COMPACT_BREAKPOINT) {
        setVisibleCount(tabs.length)
        return
      }
      const items = Array.from(measure.children)
      const RESERVED_FOR_MENU = 110

      let used = 0
      let count = 0
      for (const item of items) {
        used += item.offsetWidth + 20 // gap-5
        const needsMenu = count < items.length - 1
        if (used > available - (needsMenu ? RESERVED_FOR_MENU : 0)) break
        count += 1
      }
      setVisibleCount(Math.max(1, count))
    }

    recompute()
    // Tab widths change once the web fonts swap in, and the first measurement
    // happens before that — without re-running, tabs that comfortably fit get
    // pushed into the overflow menu and stay there.
    const frame = requestAnimationFrame(recompute)
    document.fonts?.ready.then(recompute).catch(() => {})

    const observer = new ResizeObserver(recompute)
    observer.observe(container)
    observer.observe(measure)
    return () => {
      cancelAnimationFrame(frame)
      observer.disconnect()
    }
    // Keyed by the tab labels rather than array identity: the parent rebuilds
    // this array every render, which would otherwise re-run on every keystroke.
  }, [tabs.map((t) => t.label).join('|')])

  return { containerRef, measureRef, visibleCount }
}

export default function StickyNav({
  tabs,
  activeTab,
  onTabChange,
  onOpenPeople,
  onOpenReview,
  onShare,
  onDownload,
  peopleCount,
  favoritesCount,
  expiresAt,
}) {
  const { containerRef, measureRef, visibleCount } = useOverflowTabs(tabs, activeTab)
  const [menuOpen, setMenuOpen] = useState(false)
  const [downloadOpen, setDownloadOpen] = useState(false)

  useEffect(() => {
    if (!menuOpen && !downloadOpen) return
    function onClick(e) {
      if (!e.target.closest('[data-nav-menu]')) {
        setMenuOpen(false)
        setDownloadOpen(false)
      }
    }
    document.addEventListener('click', onClick)
    return () => document.removeEventListener('click', onClick)
  }, [menuOpen, downloadOpen])

  let visible = tabs.slice(0, visibleCount)
  let overflow = tabs.slice(visibleCount)

  // The active tab must always be reachable without opening the menu.
  const activeInOverflow = overflow.find((t) => t.key === activeTab)
  if (activeInOverflow) {
    visible = [...visible.slice(0, -1), activeInOverflow]
    overflow = tabs.filter((t) => !visible.includes(t))
  }

  const tabClass = (isActive) =>
    `shrink-0 pb-1.5 text-sm whitespace-nowrap ${
      isActive ? 'border-b-[1.5px] border-gold-light text-ink' : 'text-muted hover:text-ink'
    }`

  return (
    <div className="sticky top-0 z-20 flex flex-col gap-3 border-b border-border bg-surface px-4 py-3 md:flex-row md:items-center md:gap-5 md:px-5 md:py-4">
      {/* Off-screen copy used only to measure each tab's natural width. */}
      <div ref={measureRef} aria-hidden className="pointer-events-none invisible absolute flex gap-5">
        {tabs.map((tab) => (
          <span key={tab.key} className="shrink-0 pb-1.5 text-sm whitespace-nowrap">
            {tab.label}
          </span>
        ))}
      </div>

      <div
        ref={containerRef}
        className="flex min-w-0 flex-1 items-center gap-5 overflow-x-auto md:overflow-x-visible"
      >
        {visible.map((tab) => (
          <button
            key={tab.key}
            type="button"
            onClick={() => onTabChange(tab.key)}
            className={tabClass(activeTab === tab.key)}
          >
            {tab.label}
          </button>
        ))}

        {overflow.length > 0 && (
          <div className="relative shrink-0" data-nav-menu>
            <button
              type="button"
              onClick={() => setMenuOpen((v) => !v)}
              className="flex items-center gap-1 pb-1.5 text-sm text-muted hover:text-ink"
            >
              Mai multe
              <svg width="12" height="12" viewBox="0 0 24 24" fill="none">
                <path d="M6 9l6 6 6-6" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </button>
            {menuOpen && (
              <div className="absolute top-9 left-0 z-30 w-52 overflow-hidden rounded-md border border-border bg-surface py-1 shadow-lg">
                {overflow.map((tab) => (
                  <button
                    key={tab.key}
                    type="button"
                    onClick={() => {
                      onTabChange(tab.key)
                      setMenuOpen(false)
                    }}
                    className="block w-full px-4 py-2 text-left text-[13px] text-ink hover:bg-bg"
                  >
                    {tab.label}
                  </button>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      <div className="-mx-1 flex shrink-0 items-center gap-4 overflow-x-auto px-1 md:mx-0 md:gap-5 md:overflow-x-visible md:px-0">
        {peopleCount > 0 && (
          <button
            type="button"
            onClick={onOpenPeople}
            className="flex items-center gap-1.5 text-[13px] text-ink hover:text-gold"
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
              <circle cx="9" cy="8" r="3.2" stroke="currentColor" strokeWidth="1.4" />
              <path d="M3.5 19c0-3 2.5-4.8 5.5-4.8s5.5 1.8 5.5 4.8" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
              <path d="M16 5.5a3 3 0 0 1 0 5.6M17.5 14.6c2 .6 3.5 2.2 3.5 4.4" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
            </svg>
            <span className="hidden sm:inline">Persoane</span>
            <span className="text-muted">{peopleCount}</span>
          </button>
        )}

        <button
          type="button"
          onClick={() => onTabChange('favorites')}
          className={`flex items-center gap-1.5 text-[13px] hover:text-gold ${
            activeTab === 'favorites' ? 'text-gold' : 'text-ink'
          }`}
        >
          <svg width="16" height="16" viewBox="0 0 24 24" fill={favoritesCount ? 'currentColor' : 'none'}>
            <path
              d="M12 21s-7.5-4.6-10-9.1C.5 8.4 2.2 4.8 5.8 4.1 8 3.7 10 4.8 12 7c2-2.2 4-3.3 6.2-2.9 3.6.7 5.3 4.3 3.8 7.8C19.5 16.4 12 21 12 21Z"
              stroke="currentColor"
              strokeWidth="1.4"
            />
          </svg>
          <span className="hidden sm:inline">Favorite</span>
          {favoritesCount > 0 && <span className="text-muted">{favoritesCount}</span>}
        </button>

        <button type="button" onClick={onShare} className="flex items-center gap-1.5 text-[13px] text-ink hover:text-gold">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
            <path
              d="M17 8a3 3 0 1 0-2.83-4H14a3 3 0 0 0 .16 2.1L8.9 9.09a3 3 0 1 0 0 5.82l5.25 3.09A3 3 0 1 0 17 16a2.98 2.98 0 0 0-2.16.92L9.6 13.83a3 3 0 0 0 0-3.66l5.24-3.09c.55.57 1.32.92 2.16.92Z"
              stroke="currentColor"
              strokeWidth="1.4"
            />
          </svg>
          <span className="hidden sm:inline">Share</span>
        </button>

        <button type="button" onClick={onOpenReview} className="flex items-center gap-1.5 text-[13px] text-ink hover:text-gold">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
            <path
              d="M21 12a8 8 0 0 1-11.6 7.1L4 20.5l1.4-5.4A8 8 0 1 1 21 12Z"
              stroke="currentColor"
              strokeWidth="1.4"
              strokeLinejoin="round"
            />
          </svg>
          <span className="hidden sm:inline">Recenzie</span>
        </button>

        {expiresAt && (
          <span className="hidden text-[13px] text-muted lg:inline">
            Disponibilă până la <span className="text-gold">{formatExpiry(expiresAt)}</span>
          </span>
        )}

        <div className="relative" data-nav-menu>
          <button
            type="button"
            onClick={() => setDownloadOpen((v) => !v)}
            className="flex shrink-0 items-center gap-2 rounded-md border border-ink px-3 py-2 text-[13px] font-medium whitespace-nowrap text-ink hover:bg-ink hover:text-white md:px-5 md:py-2.5 md:text-sm"
          >
            Descarcă<span className="hidden sm:inline">&nbsp;pozele</span>
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none">
              <path d="M6 9l6 6 6-6" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </button>
          {downloadOpen && (
            <div className="absolute top-12 right-0 z-30 w-60 overflow-hidden rounded-md border border-border bg-surface py-1 shadow-lg">
              {onDownload.options.map((option) => (
                <button
                  key={option.key}
                  type="button"
                  onClick={() => {
                    option.onSelect()
                    setDownloadOpen(false)
                  }}
                  disabled={option.disabled}
                  className="block w-full px-4 py-2.5 text-left text-[13px] text-ink hover:bg-bg disabled:text-muted disabled:hover:bg-transparent"
                >
                  {option.label}
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

export { ALL_TAB }
