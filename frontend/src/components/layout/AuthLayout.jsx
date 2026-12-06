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
          <i className="bi bi-info-circle" /> In development — payments are simulated.
        </p>
      </aside>

      <main id="main-content" className="sd-auth-main">
        <div className="sd-auth-panel">
          <div className="sd-auth-mobile-logo"><Logo /></div>
          <h1 className="sd-auth-title">{title}</h1>
          {subtitle && <p className="sd-auth-subtitle">{subtitle}</p>}
          {children}
          {footer && <div className="sd-auth-footer">{footer}</div>}
        </div>
      </main>
    </div>
  )
}
