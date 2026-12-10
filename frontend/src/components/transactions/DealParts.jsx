import { formatDateTime, formatKES, timeLeft } from '../../utils/format.js'
import './transactions.css'

/**
 * Price, SafeDeal's fee and the total the buyer pays. The buyer pays the
 * fee; older deals where the seller shared it also show what the seller gets.
 */
export function FeeBreakdown({ amount, fees, feePercent, highlight }) {
  if (!fees) return null
  const sellerFee = Number(fees.seller_fee ?? fees.sellerFee ?? 0)
  const rows = [
    { label: 'Price', value: formatKES(amount) },
    { label: `SafeDeal fee (${Number(feePercent)}%)`, value: formatKES(fees.fee) },
    { label: 'Total the buyer pays', value: formatKES(fees.buyer_pays ?? fees.buyerPays), strong: true, me: highlight === 'buyer' },
  ]
  if (sellerFee > 0 || highlight === 'seller') {
    rows.push({ label: 'Seller receives', value: formatKES(fees.seller_receives ?? fees.sellerReceives), strong: true, me: highlight === 'seller' })
  }
  return (
    <dl className="sd-fees">
      {rows.map((row) => (
        <div key={row.label} className={`sd-fees__row ${row.strong ? 'is-total' : ''} ${row.me ? 'is-me' : ''}`}>
          <dt>
            {row.label}
            {row.me && <span className="sd-fees__you">You</span>}
          </dt>
          <dd className="sd-figure">{row.value}</dd>
        </div>
      ))}
    </dl>
  )
}

/** One person on a deal: their name, or who is still awaited. */
export function Party({ role, person, isMe }) {
  return (
    <div className="sd-party">
      <span className="sd-party__role">{role}</span>
      {person ? (
        <span className="sd-party__name">
          {person.name}
          {isMe && <span className="sd-party__you"> (you)</span>}
        </span>
      ) : (
        <span className="sd-party__waiting">Waiting for the {role.toLowerCase()} to accept</span>
      )}
    </div>
  )
}

/** "Accept by 12 Dec 2026, 3:00 pm · 2 days 4 hours left" */
export function Deadline({ label, at }) {
  if (!at) return null
  const left = timeLeft(at)
  return (
    <p className={`sd-deadline ${left ? '' : 'is-past'}`}>
      <i className="bi bi-clock" aria-hidden="true" />
      <span>
        {label} <strong>{formatDateTime(at)}</strong>
        {left ? <> · {left} left</> : ' · time is up'}
      </span>
    </p>
  )
}
