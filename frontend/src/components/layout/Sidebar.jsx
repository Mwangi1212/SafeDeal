import { NavLink } from 'react-router-dom'

import Logo from '../brand/Logo.jsx'

/**
 * Main navigation for signed-in users. Items marked `soon` belong to later
 * development phases and are shown disabled so the layout is final.
 */
const NAV = [
  {
    heading: 'Overview',
    items: [{ to: '/dashboard', icon: 'grid-1x2', label: 'Dashboard' }],
  },
  {
    heading: 'Transactions',
    items: [
      { to: '/transactions/new', icon: 'plus-circle', label: 'New transaction' },
      { to: '/transactions', icon: 'arrow-left-right', label: 'My transactions', end: true },
      { icon: 'exclamation-octagon', label: 'Disputes', soon: true },
      { icon: 'clock-history', label: 'History', soon: true },
    ],
  },
  {
    heading: 'Account',
    items: [
      { icon: 'bell', label: 'Notifications', soon: true },
      { to: '/profile', icon: 'person-circle', label: 'Profile' },
    ],
  },
]

export default function Sidebar({ open, onClose, onLogout }) {
  return (
    <>
      <aside id="sd-sidebar" className={`sd-sidebar ${open ? 'is-open' : ''}`} aria-label="Account navigation">
        <div className="sd-sidebar-head">
          <Logo variant="light" to="/dashboard" />
          <button type="button" className="sd-sidebar-close d-lg-none" onClick={onClose} aria-label="Close menu">
            <i className="bi bi-x-lg" aria-hidden="true" />
          </button>
        </div>

        <nav className="sd-sidebar-nav">
          {NAV.map((group) => (
            <div key={group.heading} className="sd-sidebar-group">
              <p className="sd-sidebar-heading">{group.heading}</p>
              <ul>
                {group.items.map((item) => (
                  <li key={item.label}>
                    {item.soon ? (
                      <span className="sd-sidebar-link is-disabled" aria-disabled="true">
                        <i className={`bi bi-${item.icon}`} aria-hidden="true" />
                        {item.label}
                        <span className="sd-soon">Soon</span>
                      </span>
                    ) : (
                      <NavLink to={item.to} end={item.end} className="sd-sidebar-link" onClick={onClose}>
                        <i className={`bi bi-${item.icon}`} aria-hidden="true" />
                        {item.label}
                      </NavLink>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </nav>

        <button type="button" className="sd-sidebar-link sd-sidebar-logout" onClick={onLogout}>
          <i className="bi bi-box-arrow-right" aria-hidden="true" />
          Log out
        </button>
      </aside>
      {open && <div className="sd-sidebar-backdrop d-lg-none" onClick={onClose} aria-hidden="true" />}
    </>
  )
}
