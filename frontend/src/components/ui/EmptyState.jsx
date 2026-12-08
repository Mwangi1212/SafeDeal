import { useId } from 'react'

import './ui.css'

/**
 * A friendly "nothing here yet" block: icon, title, short explanation and an
 * optional next step. Use it wherever a list or area has no data, so the user
 * never meets a blank space and always knows what to do next.
 *
 *   <EmptyState
 *     icon="shield-check"
 *     title="No transactions yet"
 *     action={<Link to="/how-it-works" className="btn btn-outline-primary">See how it works</Link>}
 *   >
 *     When you buy or sell through SafeDeal, your deals will appear here.
 *   </EmptyState>
 *
 * icon:         a Bootstrap Icons name without the "bi-" prefix.
 * headingLevel: keeps the page outline correct (2 on a page, 3 inside a panel).
 * className:    extra classes, e.g. "sd-card h-100" to show it as a card.
 */
export default function EmptyState({
  icon = 'inbox',
  title,
  children,
  action,
  headingLevel = 2,
  className = '',
}) {
  const titleId = useId()
  const Heading = `h${headingLevel}`

  return (
    <section className={`sd-empty ${className}`.trim()} aria-labelledby={titleId}>
      <span className="sd-icon-tile">
        <i className={`bi bi-${icon}`} aria-hidden="true" />
      </span>
      <Heading id={titleId} className="sd-empty__title">{title}</Heading>
      {children && <p className="sd-empty__text">{children}</p>}
      {action && <div className="sd-empty__action">{action}</div>}
    </section>
  )
}
