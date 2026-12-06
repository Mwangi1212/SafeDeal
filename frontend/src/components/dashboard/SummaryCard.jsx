import './dashboard.css'

/** A dashboard metric tile: icon, label, big number, optional hint. */
export default function SummaryCard({ icon, label, value, hint, tone = '' }) {
  return (
    <article className="sd-card sd-summary">
      <span className={`sd-icon-tile ${tone ? `is-${tone}` : ''}`}><i className={`bi bi-${icon}`} aria-hidden="true" /></span>
      <div>
        <p className="sd-summary-label">{label}</p>
        <p className="sd-summary-value sd-figure">{value}</p>
        {hint && <p className="sd-summary-hint">{hint}</p>}
      </div>
    </article>
  )
}
