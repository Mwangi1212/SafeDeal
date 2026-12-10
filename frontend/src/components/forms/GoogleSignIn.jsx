import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'

import { fetchGoogleConfig, googleSignIn } from '../../api/auth.js'
import { parseApiError } from '../../api/errors.js'
import { useAuth } from '../../context/AuthContext.jsx'
import FormAlert from './FormAlert.jsx'
import './forms.css'

/**
 * "Continue with Google", followed by an "or" divider.
 *
 * The button itself is drawn by Google (Google Identity Services), as
 * Google's branding rules require. When the person picks an account, Google
 * gives us a signed token; the server checks it (apps/accounts/google.py)
 * and either signs them in straight away, with no emailed code, or sends a
 * new person to /register/google to choose a role and add a phone number.
 *
 * Shows nothing when the server has no GOOGLE_CLIENT_ID, or if Google's
 * script can't load (e.g. blocked): the email form below still works.
 *
 *   from: where to go after signing in (same as the password flow)
 *   role: a role picked on the sign-up page, carried to the finishing step
 */

const SCRIPT_URL = 'https://accounts.google.com/gsi/client'
let configPromise = null
let scriptPromise = null
let initializedFor = null
const handlerRef = { current: null } // latest page's handler (Google keeps one callback)

function loadConfig() {
  configPromise ??= fetchGoogleConfig().catch(() => { configPromise = null; return { client_id: null } })
  return configPromise
}

function loadScript() {
  scriptPromise ??= new Promise((resolve, reject) => {
    const script = document.createElement('script')
    script.src = SCRIPT_URL
    script.async = true
    script.onload = () => resolve(window.google)
    script.onerror = () => { scriptPromise = null; reject(new Error('Google script failed to load')) }
    document.head.appendChild(script)
  })
  return scriptPromise
}

export default function GoogleSignIn({ from = '/dashboard', role = '', text = 'continue_with' }) {
  const { signedInWith } = useAuth()
  const navigate = useNavigate()
  const slot = useRef(null)
  const [ready, setReady] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  // Always call the newest version of this handler (props may change).
  handlerRef.current = async ({ credential }) => {
    setBusy(true)
    setError('')
    try {
      const result = await googleSignIn(credential)
      if (result.user) {
        signedInWith(result.user)
        navigate(from, { replace: true })
      } else {
        navigate('/register/google', { state: { from, role } })
      }
    } catch (err) {
      setError(parseApiError(err).formError)
    } finally {
      setBusy(false)
    }
  }

  useEffect(() => {
    let alive = true
    ;(async () => {
      const { client_id: clientId } = await loadConfig()
      if (!clientId || !alive) return
      let google
      try {
        google = await loadScript()
      } catch {
        return // blocked or offline: just don't show the button
      }
      if (!alive || !slot.current) return
      if (initializedFor !== clientId) {
        google.accounts.id.initialize({
          client_id: clientId,
          callback: (response) => handlerRef.current?.(response),
          ux_mode: 'popup',
          context: text === 'signup_with' ? 'signup' : 'signin',
        })
        initializedFor = clientId
      }
      // Google's button takes a width in pixels (200 to 400).
      const width = Math.max(200, Math.min(400, Math.floor(slot.current.offsetWidth || 400)))
      google.accounts.id.renderButton(slot.current, {
        type: 'standard', theme: 'outline', size: 'large', shape: 'rectangular',
        text, logo_alignment: 'center', width,
      })
      setReady(true)
    })()
    return () => { alive = false }
  }, [text])

  return (
    <div className={`sd-google ${ready ? 'is-ready' : ''}`}>
      <FormAlert>{error}</FormAlert>
      <div ref={slot} className="sd-google__button" aria-busy={busy || undefined} />
      {busy && <p className="sd-google__busy" role="status">Signing you in with Google…</p>}
      {ready && <div className="sd-or" role="separator"><span>or use your email</span></div>}
    </div>
  )
}
