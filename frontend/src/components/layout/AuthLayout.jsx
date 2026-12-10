import Logo from '../brand/Logo.jsx'
import './auth-layout.css'

const POINTS = [
  { icon: 'shield-lock', text: 'Payments held until the agreed conditions are met' },
  { icon: 'activity', text: 'One shared timeline for buyer and seller' },
  { icon: 'people', text: 'A fair, evidence-based dispute process' },
]

/** Split-screen layout for login, register and password pages. */
export default function AuthLayout({ title, subtitle, children, footer }) {
  return (
    <div className="sd-auth">
      <aside className="sd-auth-brand" aria-hidden="true">
        <Logo variant="light" />
        <div>
          <h2>Your money stays protected until your deal is done.</h2>
          <ul>
            {POINTS.map((p) => (
              <li key={p.text}><i className={`bi bi-${p.icon}`} />{p.text}</li>
            ))}
          </ul>
        </div>
        <p className="sd-auth-brand-note">
          <i className="bi bi-info-circle" /> In development — M-Pesa test system, no real money moves.
        </p>
      </aside>

      <main id="main-content" className="sd-auth-main">
        <div className="sd-auth-panel">
          <div className="sd-auth-mobile-logo"><Logo /></div>
          {/* Title, subtitle and form slide in one after another (sd-enter in theme.css). */}
          <h1 className="sd-auth-title sd-enter" style={{ '--sd-delay': 0 }}>{title}</h1>
          {subtitle && <p className="sd-auth-subtitle sd-enter" style={{ '--sd-delay': 1 }}>{subtitle}</p>}
          <div className="sd-enter" style={{ '--sd-delay': 2 }}>{children}</div>
          {footer && <div className="sd-auth-footer sd-enter" style={{ '--sd-delay': 3 }}>{footer}</div>}
        </div>
      </main>
    </div>
  )
}
