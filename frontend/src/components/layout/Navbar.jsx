import { useEffect, useState } from 'react'
import { Link, NavLink, useLocation } from 'react-router-dom'

import { useAuth } from '../../context/AuthContext.jsx'
import Logo from '../brand/Logo.jsx'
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
 */
export default function Navbar() {
  const [open, setOpen] = useState(false)
  const location = useLocation()
  const { isAuthenticated } = useAuth()

  // Close the mobile menu after navigating.
  useEffect(() => setOpen(false), [location.pathname])

  return (
    <header className="sd-navbar">
      <nav className="container sd-navbar-inner" aria-label="Main">
        <Logo variant="light" />

        <button
          type="button"
          className="sd-navbar-toggle d-lg-none"
          aria-controls="sd-main-menu"
          aria-expanded={open}
          aria-label={open ? 'Close menu' : 'Open menu'}
          onClick={() => setOpen((v) => !v)}
        >
          <i className={`bi ${open ? 'bi-x-lg' : 'bi-list'}`} aria-hidden="true" />
        </button>

        <div id="sd-main-menu" className={`sd-navbar-menu ${open ? 'is-open' : ''}`}>
          <ul className="sd-navbar-links">
            {PUBLIC_LINKS.map((link) => (
              <li key={link.to}>
                <NavLink to={link.to} end={link.end} className="sd-navbar-link">
                  {link.label}
                </NavLink>
              </li>
            ))}
          </ul>
          <div className="sd-navbar-actions">
            {isAuthenticated ? (
              <Link to="/dashboard" className="btn btn-primary">
                <i className="bi bi-grid-1x2 me-2" aria-hidden="true" />Go to dashboard
              </Link>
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
