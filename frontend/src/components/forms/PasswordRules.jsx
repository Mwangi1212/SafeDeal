import './forms.css'

/**
 * Live hints for the password rules the server enforces. These are only a
 * guide while typing: the server's validators make the final decision
 * (they also reject common passwords and ones too similar to your name).
 */
export function checkPassword(password, confirm) {
  return [
    { key: 'length', label: 'At least 10 characters', met: password.length >= 10 },
    { key: 'numeric', label: 'Not only numbers', met: password.length > 0 && !/^\d+$/.test(password) },
    ...(confirm !== undefined
      ? [{ key: 'match', label: 'Both passwords match', met: password.length > 0 && password === confirm }]
      : []),
  ]
}

export default function PasswordRules({ password, confirm }) {
  return (
    <ul className="sd-pw-rules" aria-label="Password requirements">
      {checkPassword(password, confirm).map((rule) => (
        <li key={rule.key} className={rule.met ? 'is-met' : ''}>
          <i className={`bi ${rule.met ? 'bi-check-circle-fill' : 'bi-circle'}`} aria-hidden="true" />
          {rule.label}
          <span className="visually-hidden">{rule.met ? ' — done' : ' — not yet'}</span>
        </li>
      ))}
    </ul>
  )
}
