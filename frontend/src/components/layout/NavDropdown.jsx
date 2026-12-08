import { useEffect, useId, useRef } from 'react'
import { Link, useLocation } from 'react-router-dom'

/**
 * One navbar dropdown (Buyers / Sellers / Agents).
 *
 * A disclosure: a real <button> with aria-expanded that shows a panel of
 * links. Opening is controlled by the Navbar (`open` / `onToggle`) so only
 * one dropdown is open at a time. Closes on Escape (focus returns to the
 * button) and on a click outside. On phones the panel expands in place
 * inside the mobile menu (see layout.css).
 */
export default function NavDropdown({ section, open, onToggle, onClose }) {
  const panelId = useId()
  const wrapperRef = useRef(null)
  const buttonRef = useRef(null)
  const { pathname } = useLocation()
  const active = pathname === section.path

  useEffect(() => {
    if (!open) return undefined
    const onKey = (e) => {
      if (e.key === 'Escape') {
        onClose()
        buttonRef.current?.focus()
      }
    }
    const onPointer = (e) => {
      if (!wrapperRef.current?.contains(e.target)) onClose()
    }
    document.addEventListener('keydown', onKey)
    document.addEventListener('mousedown', onPointer)
    return () => {
      document.removeEventListener('keydown', onKey)
      document.removeEventListener('mousedown', onPointer)
    }
  }, [open, onClose])

  return (
    <li className={`sd-nav-dropdown ${open ? 'is-open' : ''}`} ref={wrapperRef}>
      <button
        ref={buttonRef}
        type="button"
        className={`sd-navbar-link sd-nav-dropdown__toggle ${active ? 'active' : ''}`}
        aria-expanded={open}
        aria-controls={panelId}
        onClick={onToggle}
      >
        {section.label}
        <i className="bi bi-chevron-down sd-nav-dropdown__chevron" aria-hidden="true" />
      </button>

      {/* Clicking any link inside closes the panel, even when it points to
          the page already open (the route wouldn't change). Enter on a
          focused link also fires this click. */}
      <div id={panelId} className="sd-nav-dropdown__panel" hidden={!open}
        onClick={(e) => { if (e.target.closest('a')) onClose() }}>
        <ul className="sd-nav-dropdown__list">
          {section.services.map((service) => (
            <li key={service.id}>
              <Link to={`${section.path}#${service.id}`} className="sd-nav-dropdown__item">
                <i className={`bi bi-${service.icon} sd-nav-dropdown__icon`} aria-hidden="true" />
                <span>
                  <strong>{service.title}</strong>
                  <span className="sd-nav-dropdown__summary">{service.summary}</span>
                </span>
              </Link>
            </li>
          ))}
        </ul>
        <div className="sd-nav-dropdown__footer">
          <span className="sd-nav-dropdown__trust">
            <i className="bi bi-patch-check" aria-hidden="true" /> {section.trust}
          </span>
          <Link to={`/register?role=${section.role}`} className="sd-nav-dropdown__cta">
            {section.cta} <i className="bi bi-arrow-right" aria-hidden="true" />
          </Link>
        </div>
        <Link to={section.path} className="sd-nav-dropdown__all">
          Everything for {section.label.toLowerCase()}
        </Link>
      </div>
    </li>
  )
}
