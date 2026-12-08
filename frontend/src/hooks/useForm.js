import { useCallback, useRef, useState } from 'react'

import { parseApiError } from '../api/errors.js'

/**
 * Small form-state helper shared by every form.
 *
 *   const form = useForm({ email: '' })
 *   <form onSubmit={form.submit(async (values) => api.call(values))}>
 *
 * submit() prevents the default browser submit, tracks `submitting`, and maps
 * API errors onto `formError` / `fieldErrors`.
 *
 * Live validation (optional):
 *
 *   const form = useForm(initial, { validate })
 *   <FormField onChange={form.handleChange} onBlur={form.handleBlur}
 *              error={form.fieldErrors.email} valid={form.isValid('email')} />
 *
 * `validate(values)` returns { field: 'message' } for every problem. A field
 * is checked when the user leaves it (blur), then re-checked on every
 * keystroke, so its error disappears as soon as it is fixed. Fields the user
 * has not reached yet stay quiet. The server still checks everything again.
 */
export default function useForm(initialValues, { validate: liveValidate } = {}) {
  const [values, setValuesState] = useState(initialValues)
  const [fieldErrors, setFieldErrors] = useState({})
  const [formError, setFormError] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [touched, setTouched] = useState({})

  // Refs hold the latest values/touched set, so event handlers never see a
  // stale copy between renders.
  const valuesRef = useRef(initialValues)
  const touchedRef = useRef({})

  const setValues = useCallback((update) => {
    setValuesState((prev) => {
      const next = typeof update === 'function' ? update(prev) : update
      valuesRef.current = next
      return next
    })
  }, [])

  const handleChange = useCallback((event) => {
    const { name, value } = event.target
    const next = { ...valuesRef.current, [name]: value }
    valuesRef.current = next
    setValuesState(next)

    if (!liveValidate) {
      // Clear a field's error as soon as the user edits it.
      setFieldErrors((prev) => (prev[name] ? { ...prev, [name]: undefined } : prev))
      return
    }
    // Re-check every field already visited: changing "password" can fix or
    // break "confirm password" too.
    const errors = liveValidate(next)
    setFieldErrors((prev) => {
      const out = { ...prev, [name]: touchedRef.current[name] ? errors[name] : undefined }
      for (const field of Object.keys(touchedRef.current)) out[field] = errors[field]
      return out
    })
  }, [liveValidate])

  const handleBlur = useCallback((event) => {
    if (!liveValidate) return
    const { name } = event.target
    touchedRef.current = { ...touchedRef.current, [name]: true }
    setTouched(touchedRef.current)
    const errors = liveValidate(valuesRef.current)
    setFieldErrors((prev) => ({ ...prev, [name]: errors[name] }))
  }, [liveValidate])

  /** True when a visited field has a value and no error: show a green tick. */
  const isValid = useCallback(
    (name) => Boolean(touched[name] && !fieldErrors[name] && String(values[name] ?? '').trim()),
    [touched, fieldErrors, values],
  )

  const submit = useCallback(
    (handler, validate = liveValidate) => async (event) => {
      event.preventDefault()
      setFormError('')
      const clientErrors = validate?.(values) ?? {}
      if (liveValidate) {
        // Submitting counts as visiting every field.
        touchedRef.current = Object.fromEntries(Object.keys(values).map((k) => [k, true]))
        setTouched(touchedRef.current)
      }
      // Drop empty entries so "no message" never counts as an error.
      const problems = Object.fromEntries(Object.entries(clientErrors).filter(([, msg]) => msg))
      if (Object.keys(problems).length) {
        setFieldErrors(problems)
        // Bring the first problem into view and put the cursor there.
        const first = document.querySelector(`[name="${Object.keys(problems)[0]}"]`)
        first?.focus({ preventScroll: true })
        first?.scrollIntoView({ block: 'center', behavior: 'smooth' })
        return
      }
      setFieldErrors({})
      setSubmitting(true)
      try {
        await handler(values)
      } catch (error) {
        const parsed = parseApiError(error)
        setFormError(parsed.formError)
        setFieldErrors(parsed.fieldErrors)
      } finally {
        setSubmitting(false)
      }
    },
    [values, liveValidate],
  )

  return {
    values, setValues, handleChange, handleBlur, isValid, touched,
    fieldErrors, formError, setFormError, submitting, submit,
  }
}
