import { NavLink } from 'react-router-dom'

import { useAuth } from '../../context/AuthContext.jsx'
import Logo from '../brand/Logo.jsx'

/** Main navigation for signed-in users. Items with `roles` show only for those roles. */
const NAV = [
  {
    heading: 'Overview',
    items: [
      { to: '/dashboard', icon: 'grid-1x2', label: 'Dashboard' },
      { to: '/wallet', icon: 'wallet2', label: 'Wallet' },
    ],
  },
  {
    heading: 'Transactions',
    items: [
      { to: '/transactions/new', icon: 'plus-circle', label: 'New transaction' },
      { to: '/transactions', icon: 'arrow-left-right', label: 'My transactions', end: true },
      { to: '/disputes', icon: 'exclamation-octagon', label: 'Disputes' },
      { to: '/history', icon: 'clock-history', label: 'History' },
    ],
  },
  {
    heading: 'Account',
    items: [
      { to: '/notifications', icon: 'bell', label: 'Notifications', badge: 'unread' },
      { to: '/profile', icon: 'person-circle', label: 'Profile' },
    ],
  },
]

export default function Sidebar({ open, onClose, onLogout, unread = 0 }) {
  const { user } = useAuth()
  const visible = (item) => !item.roles || item.roles.includes(user?.role)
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
                {group.items.filter(visible).map((item) => (
                  <li key={item.label}>
                    <NavLink to={item.to} end={item.end} className="sd-sidebar-link" onClick={onClose}>
                      <i className={`bi bi-${item.icon}`} aria-hidden="true" />
                      {item.label}
                      {item.badge === 'unread' && unread > 0 && (
                        <span className="sd-sidebar-count">
                          {unread > 99 ? '99+' : unread}
                          <span className="visually-hidden"> unread</span>
                        </span>
                      )}
                    </NavLink>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </nav>

        {/* Kept at the bottom, right above Log out, so it is always easy to find. */}
        <div className="sd-sidebar-foot">
          <NavLink to="/share" className="sd-sidebar-link" onClick={onClose}>
            <i className="bi bi-share" aria-hidden="true" />
            Share my link
          </NavLink>
          <button type="button" className="sd-sidebar-link sd-sidebar-logout" onClick={onLogout}>
            <i className="bi bi-box-arrow-right" aria-hidden="true" />
            Log out
          </button>
        </div>
      </aside>
      {open && <div className="sd-sidebar-backdrop d-lg-none" onClick={onClose} aria-hidden="true" />}
    </>
  )
}
