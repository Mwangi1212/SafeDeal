import StatusBadge from '../ui/StatusBadge.jsx'

const STEPS = [
  { label: 'Terms agreed', state: 'done' },
  { label: 'Payment secured', state: 'done' },
  { label: 'Dispatched', state: 'current' },
  { label: 'Payment released', state: 'upcoming' },
]

/**
 * Illustration of a protected transaction, built from real UI pieces
 * (status badge, timeline) rather than a stock image, so it previews what
 * using SafeDeal actually looks like. Decorative: hidden from screen readers,
 * because the hero text already says the same thing.
 */
export default function HeroVisual() {
  return (
    <div className="sd-hero-visual" aria-hidden="true">
      <div className="sd-hero-card">
        <div className="sd-hero-card-head">
          <div>
            <div className="sd-hero-ref">SD-7Q4K29</div>
            <div className="sd-hero-item">Samsung Galaxy S24 · 256GB</div>
          </div>
          <StatusBadge status="payment_secured" />
        </div>

        <div className="sd-hero-parties">
          <div className="sd-hero-party">
            <span className="sd-avatar">JM</span>
            <span className="sd-hero-party-role">Buyer</span>
          </div>

          <div className="sd-hero-escrow">
            <span className="sd-hero-escrow-line" />
            <span className="sd-hero-escrow-shield"><i className="bi bi-shield-lock-fill" /></span>
            <span className="sd-hero-escrow-line" />
          </div>

          <div className="sd-hero-party">
            <span className="sd-avatar sd-avatar--teal">AK</span>
            <span className="sd-hero-party-role">Seller</span>
          </div>
        </div>

        <div className="sd-hero-amount">
          <span>Protected amount</span>
          <strong className="sd-figure">KES 84,500.00</strong>
        </div>

        <ol className="sd-hero-steps">
          {STEPS.map((step) => (
            <li key={step.label} className={`is-${step.state}`}>
              <span className="sd-hero-step-dot">
                {step.state === 'done' && <i className="bi bi-check-lg" />}
              </span>
              {step.label}
            </li>
          ))}
        </ol>
      </div>

      <div className="sd-hero-float sd-hero-float--top">
        <span className="sd-icon-tile is-green"><i className="bi bi-lock" /></span>
        <div>
          <strong>Funds held</strong>
          <span>Released only on confirmation</span>
        </div>
      </div>

      <div className="sd-hero-float sd-hero-float--bottom">
        <span className="sd-icon-tile"><i className="bi bi-truck" /></span>
        <div>
          <strong>Tracking added</strong>
          <span>Courier ref TRK-88213</span>
        </div>
      </div>
    </div>
  )
}
