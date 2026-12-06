import axios from 'axios'

/**
 * Shared Axios instance for every call to the SafeDeal API.
 *
 * - Relative baseURL: the API is on the same origin as the app (Django in
 *   production, the Vite proxy in development).
 * - withCredentials: send the session cookie.
 * - xsrf*: Axios copies the `csrftoken` cookie into the `X-CSRFToken` header on
 *   unsafe requests, which is what Django's CSRF middleware checks.
 */
const api = axios.create({
  baseURL: '/api',
  withCredentials: true,
  xsrfCookieName: 'csrftoken',
  xsrfHeaderName: 'X-CSRFToken',
  headers: { Accept: 'application/json' },
})

/** Make sure the csrftoken cookie exists (call once when the app starts). */
export function ensureCsrfCookie() {
  return api.get('/auth/csrf/')
}

export default api
