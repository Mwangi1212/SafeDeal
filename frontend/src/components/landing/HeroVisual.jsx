import { useEffect, useState } from 'react'

import StatusBadge from '../ui/StatusBadge.jsx'

const STEP_LABELS = ['Terms agreed', 'Payment secured', 'Dispatched', 'Payment released']

/*
 * One stage of the demo deal. `token` is the thing that travels across the
 * card: money (buyer → SafeDeal, SafeDeal → seller) or the parcel (seller →
 * buyer). `stepsDone` is how many timeline steps are ticked off.
 */
const STAGES = [
  {
    status: 'awaiting_payment',
    amountLabel: 'Buyer is paying',
    token: { kind: 'money', icon: 'cash-stack', motion: 'pay' },
    active: 'buyer',
    stepsDone: 1,
    event: { icon: 'phone', tone: 'is-amber', title: 'M-Pesa payment sent', text: 'Buyer pays KES 84,500' },
  },
  {
    status: 'payment_secured',
    amountLabel: 'Held safely by SafeDeal',
    token: null,
    active: 'escrow',
    stepsDone: 2,
    event: { icon: 'lock', tone: 'is-green', title: 'Funds held', text: 'Seller can now ship safely' },
  },
  {
    status: 'shipped',
    amountLabel: 'Held safely by SafeDeal',
    token: { kind: 'parcel', icon: 'box-seam', motion: 'ship' },
    active: 'seller',
    stepsDone: 3,
    event: { icon: 'truck', tone: '', title: 'Tracking added', text: 'Courier ref TRK-88213' },
  },
  {
    status: 'completed',
    amountLabel: 'Released to seller',
    token: { kind: 'money', icon: 'cash-stack', motion: 'release' },
    active: 'seller',
    stepsDone: 4,
    event: { icon: 'check2-circle', tone: 'is-green', title: 'Buyer confirmed receipt', text: 'KES 84,500 paid to seller' },
  },
]

const STAGE_MS = 3200
// Shown, without cycling, to visitors who ask for reduced motion.
const STATIC_STAGE = 2

function prefersReducedMotion() {
  return typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
}

/**
 * Animated illustration of a protected transaction between a buyer and a
 * seller, built from real UI pieces (status badge, timeline) so it previews
 * what using SafeDeal looks like. Decorative: hidden from screen readers,
 * because the hero text already says the same thing.
 */
export default function HeroVisual() {
  const [reduced] = useState(prefersReducedMotion)
  const [index, setIndex] = useState(reduced ? STATIC_STAGE : 0)

  useEffect(() => {
    if (reduced) return undefined
    const timer = setInterval(() => setIndex((i) => (i + 1) % STAGES.length), STAGE_MS)
    return () => clearInterval(timer)
  }, [reduced])

  const stage = STAGES[index]
  const holding = stage.active === 'escrow' || stage.status === 'shipped'

  return (
    <div className="sd-hero-visual" aria-hidden="true">
      <div className="sd-hero-card">
        <div className="sd-hero-card-head">
          <div>
            <div className="sd-hero-ref">SD-7Q4K29</div>
            <div className="sd-hero-item">Samsung Galaxy S24 · 256GB</div>
          </div>
          <span key={stage.status} className="sd-hero-fade">
            <StatusBadge status={stage.status} />
          </span>
        </div>

        <div className="sd-hero-parties">
          <div className={`sd-hero-party ${stage.active === 'buyer' ? 'is-active' : ''}`}>
            <span className="sd-avatar">JM</span>
            <span className="sd-hero-party-role">Buyer</span>
          </div>

          <div className="sd-hero-escrow">
            <span className="sd-hero-escrow-line" />
            <span className={`sd-hero-escrow-shield ${holding ? 'is-holding' : ''}`}>
              <i className="bi bi-shield-lock-fill" />
            </span>
            <span className="sd-hero-escrow-line" />
            {stage.token && !reduced && (
              <span
                key={index}
                className={`sd-hero-token sd-hero-token--${stage.token.kind} is-${stage.token.motion}`}
              >
                <i className={`bi bi-${stage.token.icon}`} />
              </span>
            )}
          </div>

          <div className={`sd-hero-party ${stage.active === 'seller' ? 'is-active' : ''}`}>
            <span className="sd-avatar sd-avatar--accent">AK</span>
            <span className="sd-hero-party-role">Seller</span>
          </div>
        </div>

        <div className="sd-hero-amount">
          <span key={stage.amountLabel} className="sd-hero-fade">{stage.amountLabel}</span>
          <strong className="sd-figure">KES 84,500.00</strong>
        </div>

        <ol className="sd-hero-steps">
          {STEP_LABELS.map((label, i) => {
            const state = i < stage.stepsDone ? 'done' : i === stage.stepsDone ? 'current' : 'upcoming'
            return (
              <li key={label} className={`is-${state}`}>
                <span className="sd-hero-step-dot">
                  {state === 'done' && <i className="bi bi-check-lg" />}
                </span>
                {label}
              </li>
            )
          })}
        </ol>
      </div>

      <div key={index} className="sd-hero-float sd-hero-float--top sd-hero-float--event">
        <span className={`sd-icon-tile ${stage.event.tone}`}><i className={`bi bi-${stage.event.icon}`} /></span>
        <div>
          <strong>{stage.event.title}</strong>
          <span>{stage.event.text}</span>
        </div>
      </div>

      <div className="sd-hero-float sd-hero-float--bottom">
        <span className="sd-icon-tile is-green"><i className="bi bi-lock" /></span>
        <div>
          <strong>Money stays protected</strong>
          <span>Released only when the buyer confirms</span>
        </div>
      </div>
    </div>
  )
}
