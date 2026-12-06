import { useRef } from 'react'
import { Navigate, Outlet, useLocation } from 'react-router-dom'

import { useAuth } from '../../context/AuthContext.jsx'

export function FullPageLoader({ label = 'Loading…' }) {
  return (
    <div className="d-flex flex-column align-items-center justify-content-center gap-3" style={{ minHeight: '60vh' }} role="status">
      <span className="spinner-border text-primary" aria-hidden="true" />
      <span className="text-secondary">{label}</span>
    </div>
  )
}

/**
 * Only for signed-in users. Others go to /login, remembering where they
 * were heading so they can be sent back afterwards.
 *
 * This only improves the experience. Real protection is on the server:
 * every API endpoint checks the session itself.
 */
export function ProtectedRoute() {
  const { status } = useAuth()
  const location = useLocation()

  if (status === 'loading') return <FullPageLoader label="Checking your session…" />
  if (status === 'anonymous') return <Navigate to="/login" replace state={{ from: location.pathname }} />
  return <Outlet />
}

/**
 * Only for signed-out visitors (login, register).
 *
 * Redirects people who were *already* signed in when they arrived. Someone
 * who signs in on this page is redirected by the page itself, so it can
 * send them back to where they were heading (or show a welcome message).
 */
export function GuestRoute() {
  const { status } = useAuth()
  const arrivedSignedIn = useRef(null)

  if (status === 'loading') return <FullPageLoader />
  if (arrivedSignedIn.current === null) arrivedSignedIn.current = status === 'authenticated'
  if (arrivedSignedIn.current) return <Navigate to="/dashboard" replace />
  return <Outlet />
}
