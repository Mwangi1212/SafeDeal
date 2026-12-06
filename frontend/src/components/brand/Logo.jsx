import { Link } from 'react-router-dom'

import './Logo.css'

/**
 * SafeDeal logo: a shield (protection) holding a checkmark (a completed,
 * verified deal), plus the "SafeDeal" wordmark.
 *
 * variant="dark"  → for light backgrounds (navy shield, teal check)
 * variant="light" → for navy backgrounds  (teal shield, white check)
 */
export function LogoMark({ variant = 'dark', size = 32 }) {
  return (
    <svg
      className={`sd-logo-mark sd-logo-mark--${variant}`}
      width={size}
      height={size * 1.1}
      viewBox="0 0 40 44"
      aria-hidden="true"
      focusable="false"
    >
      <path
        className="sd-logo-shield"
        d="M20 1.5 37 7.6v12.2c0 10.9-7.1 19.2-17 22.7C10.1 39 3 30.7 3 19.8V7.6L20 1.5Z"
      />
      <path
        className="sd-logo-check"
        d="m12.5 22 5.2 5.2L28 16.6"
        fill="none"
        strokeWidth="3.6"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  )
}

export default function Logo({ variant = 'dark', size = 32, to = '/' }) {
  return (
    <Link to={to} className={`sd-logo sd-logo--${variant}`} aria-label="SafeDeal home">
      <LogoMark variant={variant} size={size} />
      <span className="sd-logo-word">
        Safe<span className="sd-logo-word-accent">Deal</span>
      </span>
    </Link>
  )
}
