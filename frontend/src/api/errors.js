/**
 * Turn an Axios error from the Django API into messages a form can show.
 *
 * Django REST Framework returns errors as either
 *   { "detail": "Message" }                    → whole-form error
 *   { "field_name": ["Message", ...], ... }     → per-field errors
 *
 * @returns {{ formError: string, fieldErrors: Record<string, string> }}
 */
export function parseApiError(error) {
  const fallback = { formError: 'Something went wrong on our side. Please try again.', fieldErrors: {} }

  if (!error?.response) {
    return { formError: 'Could not reach SafeDeal. Check your connection and try again.', fieldErrors: {} }
  }

  const { status, data } = error.response

  // Our own "please wait" messages (codes, lockouts) say exactly what to do;
  // the rate limiter's built-in one ("Request was throttled…") does not.
  const ownDetail = typeof data?.detail === 'string' && !data.detail.startsWith('Request was throttled')
    ? data.detail : ''
  if (status === 429) {
    return { formError: ownDetail || 'Too many attempts. Please wait a minute and try again.', fieldErrors: {} }
  }
  // CSRF refusals come back either as JSON ("CSRF Failed: …") or as Django's
  // HTML 403 page. Both mean the security token was missing or stale.
  const csrfRefused = status === 403 && (typeof data === 'string' || String(data?.detail ?? '').startsWith('CSRF'))
  if (csrfRefused) {
    return { formError: 'Your session has expired. Please refresh the page and try again.', fieldErrors: {} }
  }
  // 503 = a service we rely on (e.g. email) is down; the server explains which.
  if (status === 503 && ownDetail) return { formError: ownDetail, fieldErrors: {} }
  if (status >= 500 || !data || typeof data !== 'object') return fallback

  let formError = ''
  const fieldErrors = {}
  for (const [key, value] of Object.entries(data)) {
    const message = Array.isArray(value) ? value.join(' ') : String(value)
    if (key === 'code' || key === 'retry_after') continue // machine-readable extras, not messages
    if (key === 'detail' || key === 'non_field_errors') formError = message
    else fieldErrors[key] = message
  }
  if (!formError && Object.keys(fieldErrors).length === 0) return fallback
  return { formError, fieldErrors }
}
