import { TRANSACTION_STATUS } from '../../constants/transactionStatus.js'

import './ui.css'

/**
 * Coloured pill showing a transaction status (or, with `statuses`, any
 * other status map, e.g. DISPUTE_STATUS).
 * Colour is never the only signal: every badge also has an icon and a label.
 */
export default function StatusBadge({ status, className = '', statuses = TRANSACTION_STATUS }) {
  const info = statuses[status] ?? { label: status, tone: 'neutral', icon: 'circle' }
  return (
    <span className={`sd-badge sd-badge--${info.tone} ${className}`}>
      <i className={`bi bi-${info.icon}`} aria-hidden="true" />
      {info.label}
    </span>
  )
}
