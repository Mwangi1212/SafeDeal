import './forms.css'

const ICONS = { danger: 'exclamation-octagon', success: 'check-circle', info: 'info-circle', warning: 'exclamation-triangle' }

/** Message box at the top of a form. Announced by screen readers. */
export default function FormAlert({ type = 'danger', children }) {
  if (!children) return null
  return (
    <div className={`sd-alert sd-alert--${type}`} role={type === 'danger' ? 'alert' : 'status'}>
      <i className={`bi bi-${ICONS[type]}`} aria-hidden="true" />
      <div>{children}</div>
    </div>
  )
}
