import { formatDateTime, formatKES, timeLeft } from '../../utils/format.js'
import './transactions.css'

/** Fee breakdown: price, SafeDeal fee and who pays it, totals for each side. */
export function FeeBreakdown({ amount, fees, feePercent, feePayerLabel, highlight }) {
  if (!fees) return null
  const rows = [
    { label: 'Item price', value: formatKES(amount) },
    { label: `SafeDeal fee (${Number(feePercent)}%)`, value: formatKES(fees.fee), note: feePayerLabel },
    { label: 'Buyer pays', value: formatKES(fees.buyer_pays ?? fees.buyerPays), strong: true, me: highlight === 'buyer' },
    { label: 'Seller receives', value: formatKES(fees.seller_receives ?? fees.sellerReceives), strong: true, me: highlight === 'seller' },
  ]
  return (
    <dl className="sd-fees">
      {rows.map((row) => (
        <div key={row.label} className={`sd-fees__row ${row.strong ? 'is-total' : ''} ${row.me ? 'is-me' : ''}`}>
          <dt>
            {row.label}
            {row.me && <span className="sd-fees__you">You</span>}
            {row.note && <span className="sd-fees__note">{row.note}</span>}
          </dt>
          <dd className="sd-figure">{row.value}</dd>
        </div>
      ))}
    </dl>
  )
}

/** One party of a deal: name and a verified mark, or who is still awaited. */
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
