/** Display helpers for money and dates. Kenyan formats, Nairobi time. */

const WHOLE = new Intl.NumberFormat('en-KE', { maximumFractionDigits: 0 })
const CENTS = new Intl.NumberFormat('en-KE', { minimumFractionDigits: 2, maximumFractionDigits: 2 })

/** "KES 45,000" / "KES 1,125.50": cents only when there are any. Accepts the API's string amounts. */
export function formatKES(value) {
  const number = Number(value)
  if (!Number.isFinite(number)) return '—'
  return `KES ${Number.isInteger(Math.round(number * 100) / 100) ? WHOLE.format(number) : CENTS.format(number)}`
}

const DATE_TIME = new Intl.DateTimeFormat('en-KE', {
  day: 'numeric', month: 'short', year: 'numeric', hour: 'numeric', minute: '2-digit', timeZone: 'Africa/Nairobi',
})
const DATE = new Intl.DateTimeFormat('en-KE', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'Africa/Nairobi' })

export const formatDateTime = (iso) => (iso ? DATE_TIME.format(new Date(iso)) : '—')
export const formatDate = (iso) => (iso ? DATE.format(new Date(iso)) : '—')

/** "2 days 4 hours", "3 hours", "12 minutes", or "" when the time has passed. */
export function timeLeft(iso, now = Date.now()) {
  const ms = new Date(iso).getTime() - now
  if (!iso || ms <= 0) return ''
  const minutes = Math.floor(ms / 60000)
  const days = Math.floor(minutes / 1440)
  const hours = Math.floor((minutes % 1440) / 60)
  const plural = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`
  if (days) return hours ? `${plural(days, 'day')} ${plural(hours, 'hour')}` : plural(days, 'day')
  if (hours) return plural(hours, 'hour')
  return plural(Math.max(minutes, 1), 'minute')
}

/** Client-side fee preview, in whole shillings (M-Pesa has no cents), rounded
 * half up exactly like the server. The server recalculates and stores the
 * real figure. */
export function feeQuote(amount, feePercent, feePayer) {
  const price = Number(amount)
  if (!Number.isFinite(price) || price <= 0) return null
  const fee = Math.round((price * Number(feePercent)) / 100)
  const buyerFee = feePayer === 'buyer' ? fee : feePayer === 'seller' ? 0 : Math.round(fee / 2)
  const sellerFee = fee - buyerFee
  return {
    fee,
    buyerFee,
    sellerFee,
    buyerPays: price + buyerFee,
    sellerReceives: price - sellerFee,
  }
}

/** "just now", "5 minutes ago", "3 hours ago", "yesterday", then the date. */
export function timeAgo(iso, now = Date.now()) {
  if (!iso) return ''
  const minutes = Math.floor((now - new Date(iso).getTime()) / 60000)
  if (minutes < 1) return 'just now'
  if (minutes < 60) return `${minutes} minute${minutes === 1 ? '' : 's'} ago`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours} hour${hours === 1 ? '' : 's'} ago`
  if (hours < 48) return 'yesterday'
  return formatDate(iso)
}
