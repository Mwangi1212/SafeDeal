import { useId, useState } from 'react'

import './forms.css'

/**
 * Labelled input with help text and an error message, wired up for screen
 * readers (aria-invalid + aria-describedby). Extra props go to the <input>.
 */
export default function FormField({
  label,
  name,
  type = 'text',
  error,
  valid = false,
  help,
  optional = false,
  className = '',
  children,
  ...inputProps
}) {
  const id = useId()
  const helpId = help ? `${id}-help` : undefined
  const errorId = error ? `${id}-error` : undefined
  const describedBy = [errorId, helpId].filter(Boolean).join(' ') || undefined

  const input = (
    <input
      id={id}
      name={name}
      type={type}
      className={`form-control ${error ? 'is-invalid' : valid ? 'is-valid' : ''}`}
      aria-invalid={error ? true : undefined}
      aria-describedby={describedBy}
      {...inputProps}
    />
  )

  return (
    <div className={`sd-field ${className}`}>
      <label htmlFor={id} className="form-label">
        {label}
        {optional && <span className="sd-field-optional"> (optional)</span>}
      </label>
      {/* `children` lets wrappers (e.g. PasswordField) decorate the input. */}
      <div className="sd-field-control">
        {children ? children(input) : input}
        {/* Tick for a field that passed the live check. Screen readers hear "looks good". */}
        {valid && !error && (
          <span className="sd-field-ok"><i className="bi bi-check-circle-fill" aria-hidden="true" /><span className="visually-hidden">Looks good</span></span>
        )}
      </div>
      {error && <div id={errorId} className="sd-field-error"><i className="bi bi-exclamation-circle" aria-hidden="true" /> {error}</div>}
      {help && <div id={helpId} className="sd-field-help">{help}</div>}
    </div>
  )
}

/** Password input with a show/hide toggle. */
export function PasswordField(props) {
  const [visible, setVisible] = useState(false)
  return (
    <FormField {...props} type={visible ? 'text' : 'password'}>
      {(input) => (
        <div className="sd-password">
          {input}
          <button
            type="button"
            className="sd-password-toggle"
            onClick={() => setVisible((v) => !v)}
            aria-label={visible ? 'Hide password' : 'Show password'}
            aria-pressed={visible}
          >
            <i className={`bi ${visible ? 'bi-eye-slash' : 'bi-eye'}`} aria-hidden="true" />
          </button>
        </div>
      )}
    </FormField>
  )
}
