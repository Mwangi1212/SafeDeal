import { Link } from 'react-router-dom'

import './Logo.css'

/*
 * Ring geometry, in viewBox units (the drawing area is 40 × 26).
 * Both rings have radius 10 and sit 12 units apart, so they overlap in the
 * middle and cross at two points, (20, 5) and (20, 21).
 */
const RING_RADIUS = 10
const RING_WIDTH = 4.5

/**
 * SafeDeal logo mark: two linked rings, the buyer and the seller joined by
 * a trusted connection. Colours come from Logo.css.
 *
 * variant="dark"  → for light backgrounds (espresso + orange rings)
 * variant="light" → for espresso backgrounds (white + orange rings)
 */
export function LogoMark({ variant = 'dark', size = 38 }) {
  return (
    <svg
      className={`sd-logo-mark sd-logo-mark--${variant}`}
      width={size}
      height={size * 0.65}
      viewBox="0 0 40 26"
      aria-hidden="true"
      focusable="false"
    >
      <circle className="sd-logo-ring sd-logo-ring--base" cx="14" cy="13" r={RING_RADIUS} strokeWidth={RING_WIDTH} />
      <circle className="sd-logo-ring sd-logo-ring--accent" cx="26" cy="13" r={RING_RADIUS} strokeWidth={RING_WIDTH} />
      {/*
        The orange ring is drawn last, so on its own it would cover the first
        ring at both crossings. Redrawing this short piece of the first ring
        on top at the upper crossing makes the rings pass over and under each
        other, like chain links. The arc starts and ends clear of the orange
        ring, so its cut ends are hidden on the first ring itself.
      */}
      <path
        className="sd-logo-ring sd-logo-ring--base"
        d="M15.74 3.15A10 10 0 0 1 23.4 9.58"
        strokeWidth={RING_WIDTH}
      />
    </svg>
  )
}

export default function Logo({ variant = 'dark', size = 38, to = '/' }) {
  return (
    <Link to={to} className={`sd-logo sd-logo--${variant}`} aria-label="SafeDeal home">
      <LogoMark variant={variant} size={size} />
      <span className="sd-logo-word">
        Safe<span className="sd-logo-word-accent">Deal</span>
      </span>
    </Link>
  )
}
