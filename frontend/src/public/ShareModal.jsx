import { useState } from 'react'

export default function ShareModal({ url, onClose }) {
  const [copied, setCopied] = useState(false)

  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(url)
      setCopied(true)
      setTimeout(() => setCopied(false), 1800)
    } catch {
      /* clipboard unavailable — user can still select the text field manually */
    }
  }

  const encoded = encodeURIComponent(url)
  const socials = [
    { name: 'Facebook', href: `https://www.facebook.com/sharer/sharer.php?u=${encoded}` },
    { name: 'WhatsApp', href: `https://wa.me/?text=${encoded}` },
    { name: 'Telegram', href: `https://t.me/share/url?url=${encoded}` },
    { name: 'Viber', href: `viber://forward?text=${encoded}` },
  ]

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 px-6" onClick={onClose}>
      <div
        className="w-full max-w-sm rounded-xl bg-surface p-6 text-ink"
        onClick={(e) => e.stopPropagation()}
      >
        <p className="mb-4 font-serif text-xl">Share link</p>
        <div className="mb-4 flex items-center gap-2 rounded-md border border-border px-3 py-2.5">
          <input readOnly value={url} className="flex-1 truncate bg-transparent text-xs outline-none" />
        </div>
        <button
          type="button"
          onClick={handleCopy}
          className="mb-5 w-full rounded-md bg-ink py-2.5 text-sm text-white"
        >
          {copied ? 'Copiat!' : 'Copy the link'}
        </button>
        <div className="flex justify-center gap-5">
          {socials.map((s) => (
            <a
              key={s.name}
              href={s.href}
              target="_blank"
              rel="noreferrer"
              className="text-[11px] text-muted hover:text-ink"
            >
              {s.name}
            </a>
          ))}
        </div>
      </div>
    </div>
  )
}
