import { useId } from 'react'

import './forms.css'

/** A labelled <textarea> with the same look and accessibility as FormField. */
export default function TextAreaField({ label, name, error, help, optional, ...props }) {
  const id = useId()
  const describedBy = [error && `${id}-error`, help && `${id}-help`].filter(Boolean).join(' ') || undefined
  return (
    <div className="sd-field">
      <label htmlFor={id} className="form-label">
        {label}{optional && <span className="sd-field-optional"> (optional)</span>}
      </label>
      <textarea id={id} name={name} className={`form-control ${error ? 'is-invalid' : ''}`}
        aria-invalid={error ? true : undefined} aria-describedby={describedBy} {...props} />
      {error && <div id={`${id}-error`} className="sd-field-error"><i className="bi bi-exclamation-circle" aria-hidden="true" /> {error}</div>}
      {help && <div id={`${id}-help`} className="sd-field-help">{help}</div>}
    </div>
  )
}
