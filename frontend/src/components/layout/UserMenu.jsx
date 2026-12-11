import { useEffect, useId, useRef, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'

/** What to call someone: first name, else the part of the email before "@". */
export function displayName(user) {
  return user?.first_name?.trim() || user?.email?.split('@')[0] || 'there'
}

export function initials(user) {
  const text = `${user?.first_name?.[0] ?? ''}${user?.last_name?.[0] ?? ''}`
  return text.toUpperCase() || user?.email?.[0]?.toUpperCase() || '?'
}

/**
 * Profile dropdown in the dashboard top bar: avatar + name button that opens
 * a panel with the account links and Log out. Closes on Escape (focus returns
 * to the button), on a click outside and after navigating.
 */
export default function UserMenu({ user, onLogout }) {
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const panelId = useId()
  const wrapperRef = useRef(null)
  const buttonRef = useRef(null)
  const { pathname } = useLocation()

  useEffect(() => setOpen(false), [pathname])

  useEffect(() => {
    if (!open) return undefined
    const onKey = (e) => {
      if (e.key === 'Escape') {
        setOpen(false)
        buttonRef.current?.focus()
      }
    }
    const onPointer = (e) => {
      if (!wrapperRef.current?.contains(e.target)) setOpen(false)
    }
    document.addEventListener('keydown', onKey)
    document.addEventListener('mousedown', onPointer)
    return () => {
      document.removeEventListener('keydown', onKey)
      document.removeEventListener('mousedown', onPointer)
    }
  }, [open])

  const handleLogout = async () => {
    setBusy(true)
    try {
      await onLogout()
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className={`sd-user-menu ${open ? 'is-open' : ''}`} ref={wrapperRef}>
      <button
        ref={buttonRef}
        type="button"
        className="sd-topbar-user"
        aria-expanded={open}
        aria-controls={panelId}
        aria-label={`Account menu for ${displayName(user)}`}
        onClick={() => setOpen((v) => !v)}
      >
        <span className="sd-topbar-user-text">
          <strong>Hi, {displayName(user)}</strong>
          <span>{user?.email}</span>
        </span>
        <span className="sd-avatar sd-avatar--sm">{initials(user)}</span>
        <i className="bi bi-chevron-down sd-user-menu__chevron" aria-hidden="true" />
      </button>

      <div id={panelId} className="sd-user-menu__panel" hidden={!open}>
        <div className="sd-user-menu__head">
          <strong>{user?.full_name || displayName(user)}</strong>
          <span>{user?.email}</span>
        </div>
        <ul className="sd-user-menu__list">
          <li>
            <Link to="/profile" className="sd-user-menu__item">
              <i className="bi bi-person-circle" aria-hidden="true" />Profile
            </Link>
          </li>
          <li>
            <Link to="/transactions" className="sd-user-menu__item">
              <i className="bi bi-arrow-left-right" aria-hidden="true" />My transactions
            </Link>
          </li>
          {user?.is_admin && (
            <li>
              {/* Served by Django, not React: a real page load. */}
              <a href="/admin/" className="sd-user-menu__item">
                <i className="bi bi-shield-lock" aria-hidden="true" />Admin
              </a>
            </li>
          )}
          <li className="sd-user-menu__divider" role="separator" />
          <li>
            <button type="button" className="sd-user-menu__item sd-user-menu__logout" onClick={handleLogout} disabled={busy}>
              <i className="bi bi-box-arrow-right" aria-hidden="true" />{busy ? 'Logging out…' : 'Log out'}
            </button>
          </li>
        </ul>
      </div>
    </div>
  )
}
