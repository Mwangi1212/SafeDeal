import { useCallback, useState } from 'react'

import { parseApiError } from '../api/errors.js'

/**
 * Small form-state helper shared by every form.
 *
 *   const form = useForm({ email: '' })
 *   <form onSubmit={form.submit(async (values) => api.call(values))}>
 *
 * submit() prevents the default browser submit, tracks `submitting`, and maps
 * API errors onto `formError` / `fieldErrors`.
 */
export default function useForm(initialValues) {
  const [values, setValues] = useState(initialValues)
  const [fieldErrors, setFieldErrors] = useState({})
  const [formError, setFormError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const handleChange = useCallback((event) => {
    const { name, value } = event.target
    setValues((prev) => ({ ...prev, [name]: value }))
    // Clear a field's error as soon as the user edits it.
    setFieldErrors((prev) => (prev[name] ? { ...prev, [name]: undefined } : prev))
  }, [])

  const submit = useCallback(
    (handler, validate) => async (event) => {
      event.preventDefault()
      setFormError('')
      const clientErrors = validate?.(values) ?? {}
      if (Object.keys(clientErrors).length) {
        setFieldErrors(clientErrors)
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
    [values],
  )

  return { values, setValues, handleChange, fieldErrors, formError, setFormError, submitting, submit }
}
