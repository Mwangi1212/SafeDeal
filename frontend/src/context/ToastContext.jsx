import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'

import '../components/ui/toast.css'

/**
 * Small pop-up messages ("toasts") such as "Profile saved".
 *
 * Any component can show one:
 *
 *   const toast = useToast()
 *   toast.success('Profile saved')
 *   toast.error('Could not save your changes. Please try again.')
 *
 * Toasts are only feedback. Anything the user must not miss (a form error, a
 * blocked action) is also shown on the page itself, because a toast vanishes.
 *
 * Accessibility: success/info toasts sit in a "polite" live region, which
 * screen readers announce when they finish speaking. Errors use role="alert",
 * which is announced straight away.
 */
const ToastContext = createContext(null)

// How long each kind stays on screen (milliseconds). Errors stay longer
// because they usually need reading.
const DURATION = { success: 4000, info: 5000, error: 8000 }
const MAX_VISIBLE = 3

const ICON = {
  success: 'check-circle-fill',
  info: 'info-circle-fill',
  error: 'exclamation-octagon-fill',
}

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([])
  const nextId = useRef(1)

  const dismiss = useCallback((id) => {
    setToasts((current) => current.filter((t) => t.id !== id))
  }, [])

  const show = useCallback((kind, message) => {
    const id = nextId.current++
    // Newest last; drop the oldest when more than MAX_VISIBLE are queued.
    setToasts((current) => [...current, { id, kind, message }].slice(-MAX_VISIBLE))
    return id
  }, [])

  // useMemo keeps the same object between renders, so components using
  // useToast() do not re-render every time a toast appears.
  const api = useMemo(
    () => ({
      success: (message) => show('success', message),
      info: (message) => show('info', message),
      error: (message) => show('error', message),
      dismiss,
    }),
    [show, dismiss],
  )

  return (
    <ToastContext.Provider value={api}>
      {children}
      <div className="sd-toast-viewport" aria-live="polite">
        {toasts.map((toast) => (
          <Toast key={toast.id} toast={toast} onDismiss={dismiss} />
        ))}
      </div>
    </ToastContext.Provider>
  )
}

function Toast({ toast, onDismiss }) {
  const { id, kind, message } = toast
  const [paused, setPaused] = useState(false)

  // Auto-dismiss, but not while the pointer is over the toast or it has
  // keyboard focus, so nobody loses a message they are reading.
  useEffect(() => {
    if (paused) return undefined
    const timer = setTimeout(() => onDismiss(id), DURATION[kind])
    return () => clearTimeout(timer)
  }, [id, kind, paused, onDismiss])

  return (
    <div
      className={`sd-toast sd-toast--${kind}`}
      role={kind === 'error' ? 'alert' : 'status'}
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
      onFocus={() => setPaused(true)}
      onBlur={() => setPaused(false)}
    >
      <i className={`bi bi-${ICON[kind]} sd-toast__icon`} aria-hidden="true" />
      <p className="sd-toast__message">{message}</p>
      <button
        type="button"
        className="sd-toast__close"
        aria-label="Dismiss notification"
        onClick={() => onDismiss(id)}
      >
        <i className="bi bi-x-lg" aria-hidden="true" />
      </button>
    </div>
  )
}

export function useToast() {
  const context = useContext(ToastContext)
  if (!context) throw new Error('useToast must be used inside <ToastProvider>')
  return context
}
