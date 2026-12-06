import { useEffect, useState } from 'react'
import { Link, Outlet, useLocation, useNavigate } from 'react-router-dom'

import { useAuth } from '../../context/AuthContext.jsx'
import Sidebar from './Sidebar.jsx'
import './app-layout.css'

export function initials(user) {
  const text = `${user?.first_name?.[0] ?? ''}${user?.last_name?.[0] ?? ''}`
  return text.toUpperCase() || '?'
}

/** Shell for signed-in pages: sidebar, top bar, page content. */
export default function AppLayout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const [menuOpen, setMenuOpen] = useState(false)

  useEffect(() => {
    setMenuOpen(false)
    window.scrollTo(0, 0)
  }, [pathname])

  const handleLogout = async () => {
    await logout()
    navigate('/login', { replace: true })
  }

  return (
    <div className="sd-app">
      <a href="#main-content" className="sd-skip-link">Skip to main content</a>
      <Sidebar open={menuOpen} onClose={() => setMenuOpen(false)} onLogout={handleLogout} />

      <div className="sd-app-body">
        <header className="sd-topbar">
          <button
            type="button"
            className="sd-topbar-menu d-lg-none"
            onClick={() => setMenuOpen(true)}
            aria-label="Open menu"
            aria-controls="sd-sidebar"
            aria-expanded={menuOpen}
          >
            <i className="bi bi-list" aria-hidden="true" />
          </button>

          <div className="sd-topbar-notice">
            <i className="bi bi-info-circle" aria-hidden="true" />
            <span>Development mode: payments are simulated.</span>
          </div>

          <Link to="/profile" className="sd-topbar-user" aria-label="Your profile">
            <span className="sd-topbar-user-text">
              <strong>{user?.full_name || user?.email}</strong>
              <span>{user?.email}</span>
            </span>
            <span className="sd-avatar sd-avatar--sm">{initials(user)}</span>
          </Link>
        </header>

        <main id="main-content" tabIndex={-1} className="sd-app-main">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
