/** Formatting shared by the admin pages. */

/**
 * A plain `YYYY-MM-DD` is parsed as UTC midnight by `new Date`, which lands on
 * the previous day west of Greenwich. Anchoring it to local midnight keeps an
 * expiry date reading as the date that was typed, wherever it's opened from.
 */
function parseDate(iso) {
  return new Date(/^\d{4}-\d{2}-\d{2}$/.test(iso) ? `${iso}T00:00:00` : iso)
}

export function formatDate(iso) {
  if (!iso) return ''
  return parseDate(iso).toLocaleDateString('ro-RO', {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
  })
}

/** Whole days from today to `iso`; negative once it's in the past. */
export function daysUntil(iso) {
  if (!iso) return null
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  return Math.round((parseDate(iso) - today) / 86400000)
}

export function plural(n, one, many) {
  return `${n} ${n === 1 ? one : many}`
}
