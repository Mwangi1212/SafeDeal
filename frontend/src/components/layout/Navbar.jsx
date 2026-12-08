import { useCallback, useEffect, useState } from 'react'
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom'

import { useAuth } from '../../context/AuthContext.jsx'
import { ROLE_NAV } from '../../constants/roleNav.js'
import Logo from '../brand/Logo.jsx'
import NavDropdown from './NavDropdown.jsx'
import './layout.css'

const PUBLIC_LINKS = [
  { to: '/', label: 'Home', end: true },
  { to: '/how-it-works', label: 'How It Works' },
  { to: '/about', label: 'About' },
  { to: '/contact', label: 'Contact' },
]

/**
 * Public site navigation. The mobile menu is driven by React state rather
 * than Bootstrap's JavaScript, so React stays the single owner of the DOM.
 *
 * Order: Home, then the Buyers / Sellers / Agents dropdowns, then the other
 * PUBLIC_LINKS. Below 1200px everything moves into the menu button, where
 * the dropdowns expand in place.
 */
export default function Navbar() {
  const [open, setOpen] = useState(false)
  // Which role dropdown is open ('buyers' | 'sellers' | 'agents' | null).
  const [openMenu, setOpenMenu] = useState(null)
  const location = useLocation()
  const { isAuthenticated, logout } = useAuth()
  const navigate = useNavigate()
  const handleLogout = async () => {
    await logout()
    navigate('/', { replace: true })
  }

  // Close the mobile menu and any dropdown after navigating.
  useEffect(() => {
    setOpen(false)
    setOpenMenu(null)
  }, [location.pathname, location.hash])

  const closeMenu = useCallback(() => setOpenMenu(null), [])
  const [homeLink, ...otherLinks] = PUBLIC_LINKS
  const renderLink = (link) => (
    <li key={link.to}>
      <NavLink to={link.to} end={link.end} className="sd-navbar-link">
        {link.label}
      </NavLink>
    </li>
  )

  return (
    <header className="sd-navbar">
      <nav className="container sd-navbar-inner" aria-label="Main">
        <Logo variant="light" />

        <button
          type="button"
          className="sd-navbar-toggle d-xl-none"
          aria-controls="sd-main-menu"
          aria-expanded={open}
          aria-label={open ? 'Close menu' : 'Open menu'}
          onClick={() => setOpen((v) => !v)}
        >
          <i className={`bi ${open ? 'bi-x-lg' : 'bi-list'}`} aria-hidden="true" />
        </button>

        <div id="sd-main-menu" className={`sd-navbar-menu ${open ? 'is-open' : ''}`}>
          <ul className="sd-navbar-links">
            {renderLink(homeLink)}
            {ROLE_NAV.map((section) => (
              <NavDropdown
                key={section.key}
                section={section}
                open={openMenu === section.key}
                onToggle={() => setOpenMenu((current) => (current === section.key ? null : section.key))}
                onClose={closeMenu}
              />
            ))}
            {otherLinks.map(renderLink)}
          </ul>
          <div className="sd-navbar-actions">
            {isAuthenticated ? (
              <>
                {/* Icon-only on wide screens (the bar is full there); full label in the phone menu. */}
                <button type="button" className="btn btn-on-dark sd-navbar-logout" onClick={handleLogout} title="Log out">
                  <i className="bi bi-box-arrow-right" aria-hidden="true" />
                  <span className="sd-navbar-logout__label">Log out</span>
                </button>
                <Link to="/dashboard" className="btn btn-primary">
                  <i className="bi bi-grid-1x2 me-2" aria-hidden="true" />Go to dashboard
                </Link>
              </>
            ) : (
              <>
                <Link to="/login" className="btn btn-on-dark">Log in</Link>
                <Link to="/register" className="btn btn-primary">Get Started</Link>
              </>
            )}
          </div>
        </div>
      </nav>
    </header>
  )
}
