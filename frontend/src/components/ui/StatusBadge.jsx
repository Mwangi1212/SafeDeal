import { TRANSACTION_STATUS } from '../../constants/transactionStatus.js'

import './ui.css'

/**
 * Coloured pill showing a transaction status.
 * Colour is never the only signal: every badge also has an icon and a label.
 */
export default function StatusBadge({ status, className = '' }) {
  const info = TRANSACTION_STATUS[status] ?? { label: status, tone: 'neutral', icon: 'circle' }
  return (
    <span className={`sd-badge sd-badge--${info.tone} ${className}`}>
      <i className={`bi bi-${info.icon}`} aria-hidden="true" />
      {info.label}
    </span>
  )
}
