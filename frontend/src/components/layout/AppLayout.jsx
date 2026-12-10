import { useEffect, useState } from 'react'
import { Outlet, useLocation, useNavigate } from 'react-router-dom'

import { fetchUnreadCount, NOTIFICATIONS_CHANGED } from '../../api/notifications.js'
import { useAuth } from '../../context/AuthContext.jsx'
import Sidebar from './Sidebar.jsx'
import UserMenu from './UserMenu.jsx'
import './app-layout.css'

export { displayName, initials } from './UserMenu.jsx'

/** Shell for signed-in pages: sidebar, top bar, page content. */
export default function AppLayout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const [menuOpen, setMenuOpen] = useState(false)
  const [unread, setUnread] = useState(0)

  useEffect(() => {
    setMenuOpen(false)
    window.scrollTo(0, 0)
  }, [pathname])

  // Unread-notification count for the sidebar badge: refreshed on every page
  // change and whenever the notifications page marks something as read.
  useEffect(() => {
    let alive = true
    const refresh = () => fetchUnreadCount().then((n) => { if (alive) setUnread(n) }).catch(() => {})
    refresh()
    window.addEventListener(NOTIFICATIONS_CHANGED, refresh)
    return () => { alive = false; window.removeEventListener(NOTIFICATIONS_CHANGED, refresh) }
  }, [pathname])

  const handleLogout = async () => {
    await logout()
    navigate('/login', { replace: true })
  }

  return (
    <div className="sd-app">
      <a href="#main-content" className="sd-skip-link">Skip to main content</a>
      <Sidebar open={menuOpen} onClose={() => setMenuOpen(false)} onLogout={handleLogout} unread={unread} />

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
            <span>Development: M-Pesa test system, no real money moves.</span>
          </div>

          <UserMenu user={user} onLogout={handleLogout} />
        </header>

        <main id="main-content" tabIndex={-1} className="sd-app-main">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
