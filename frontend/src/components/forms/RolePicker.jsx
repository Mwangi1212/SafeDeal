import { ROLES } from '../../constants/roles.js'

import './forms.css'

/**
 * "I'm joining as…" choice, shown as three cards.
 *
 * Each card is a real <input type="radio"> inside a <label>, so clicking the
 * card selects it, arrow keys move between options and screen readers
 * announce "Buyer, radio button, 1 of 3". The look is in forms.css.
 * onChange receives a normal change event, so it works with useForm.
 */
export default function RolePicker({ name = 'role', value, onChange, error, legend = 'I am joining SafeDeal as' }) {
  const errorId = error ? `${name}-error` : undefined
  return (
    <fieldset className="sd-field sd-role-picker" aria-describedby={errorId}>
      <legend className="form-label">{legend}</legend>
      <div className="sd-role-options">
        {ROLES.map((role) => (
          <label key={role.value} className={`sd-role-option ${value === role.value ? 'is-selected' : ''}`}>
            <input
              type="radio"
              name={name}
              value={role.value}
              checked={value === role.value}
              onChange={onChange}
              className="visually-hidden"
              aria-invalid={error ? true : undefined}
            />
            <span className="sd-role-icon"><i className={`bi bi-${role.icon}`} aria-hidden="true" /></span>
            <span className="sd-role-text">
              <strong>{role.label}</strong>
              <span>{role.description}</span>
            </span>
            <i className="bi bi-check-circle-fill sd-role-check" aria-hidden="true" />
          </label>
        ))}
      </div>
      {error && <div id={errorId} className="sd-field-error"><i className="bi bi-exclamation-circle" aria-hidden="true" /> {error}</div>}
      <p className="sd-field-help mb-0">Your role is fixed once your account is created, to keep deals safe from impersonation.</p>
    </fieldset>
  )
}
