import { useRef } from 'react'
import { Navigate, Outlet, useLocation } from 'react-router-dom'

import { useAuth } from '../../context/AuthContext.jsx'
import { LoadingRegion, Skeleton, SkeletonText } from '../ui/Skeleton.jsx'
import '../layout/app-layout.css'

export function FullPageLoader({ label = 'Loading…' }) {
  return (
    <div className="d-flex flex-column align-items-center justify-content-center gap-3" style={{ minHeight: '60vh' }} role="status">
      <span className="spinner-border text-primary" aria-hidden="true" />
      <span className="text-secondary">{label}</span>
    </div>
  )
}

/**
 * Placeholder for the signed-in area while the session is being checked.
 * It reuses the real layout classes (dark sidebar, white top bar, beige
 * page), so when the dashboard arrives only the content changes and the
 * frame stays still. The sidebar is left empty on purpose: grey blocks on
 * the dark background would look heavier than the real menu.
 */
export function AppShellSkeleton({ label = 'Checking your session…' }) {
  return (
    <div className="sd-app">
      <aside className="sd-sidebar" aria-hidden="true" />
      <div className="sd-app-body">
        <header className="sd-topbar" aria-hidden="true">
          <Skeleton width={180} className="d-none d-md-block" />
          <span className="ms-auto d-flex align-items-center gap-2">
            <Skeleton width={110} className="d-none d-sm-block" />
            <Skeleton variant="circle" width={38} height={38} />
          </span>
        </header>
        <main className="sd-app-main">
          <LoadingRegion label={label}>
            <div className="sd-page-header">
              <div className="w-100" style={{ maxWidth: 360 }}>
                <Skeleton width="55%" height="1.8rem" />
                <Skeleton width="90%" className="mt-2" />
              </div>
            </div>
            <div className="row g-3 mb-3">
              {[0, 1, 2].map((i) => (
                <div className="col-md-4" key={i}>
                  <div className="sd-card p-3">
                    <SkeletonText lines={2} />
                  </div>
                </div>
              ))}
            </div>
            <div className="sd-card p-4">
              <Skeleton width="30%" height="1.2rem" className="mb-3" />
              <SkeletonText lines={4} />
            </div>
          </LoadingRegion>
        </main>
      </div>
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

  if (status === 'loading') return <AppShellSkeleton />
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
