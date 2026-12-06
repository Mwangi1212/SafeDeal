import { useEffect } from 'react'
import { Outlet, useLocation } from 'react-router-dom'

import Footer from './Footer.jsx'
import Navbar from './Navbar.jsx'

/** Shell for the public (logged-out) pages: navbar, page content, footer. */
export default function PublicLayout() {
  const { pathname, hash } = useLocation()

  // Start each new page at the top, unless the link targets a #section.
  useEffect(() => {
    if (!hash) window.scrollTo(0, 0)
  }, [pathname, hash])

  return (
    <div className="sd-page">
      <a href="#main-content" className="sd-skip-link">Skip to main content</a>
      <Navbar />
      <main id="main-content" tabIndex={-1} className="sd-page-main">
        <Outlet />
      </main>
      <Footer />
    </div>
  )
}
