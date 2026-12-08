import { useEffect, useRef, useState } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'

import { parseApiError } from '../../api/errors.js'
import FormAlert from '../../components/forms/FormAlert.jsx'
import StepIndicator, { SIGNUP_STEPS } from '../../components/forms/StepIndicator.jsx'
import SubmitButton from '../../components/forms/SubmitButton.jsx'
import AuthLayout from '../../components/layout/AuthLayout.jsx'
import { useAuth } from '../../context/AuthContext.jsx'
import useCountdown, { formatSeconds } from '../../hooks/useCountdown.js'
import usePageTitle from '../../hooks/usePageTitle.js'
import { safeRedirect } from './redirects.js'

const COPY = {
  login: {
    title: 'Check your email',
    lead: 'For your security, every sign-in needs a code. We sent a 6-digit code to',
    button: 'Verify and sign in',
  },
  verify_email: {
    title: 'Confirm your email',
    lead: 'One last step. We sent a 6-digit code to',
    button: 'Confirm and continue',
  },
}

/**
 * Step 2 of signing in or signing up: enter the code we emailed.
 *
 * The page is reached from Login/Register. If there is no code waiting
 * (e.g. someone opens /verify directly, or the 15 minutes ran out) it sends
 * them to the login page.
 */
export default function VerifyCodePage() {
  usePageTitle('Enter your code')
  const { pending, isAuthenticated, verifyCode, resendCode, cancelVerification } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const inputRef = useRef(null)

  const [code, setCode] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [resending, setResending] = useState(false)

  const expiresIn = useCountdown(pending?.expires_in, pending)
  const resendIn = useCountdown(pending?.resend_in, pending)

  useEffect(() => { inputRef.current?.focus() }, [])

  // Just verified: the page is navigating away, so render nothing meanwhile.
  if (!pending && isAuthenticated) return null
  if (!pending) return <Navigate to="/login" replace />
  const copy = COPY[pending.purpose] ?? COPY.login
  // Allow a line break only after the "@", never in the middle of a word.
  const [emailUser, emailDomain] = pending.email.split('@')

  const finish = () => {
    const target = safeRedirect(location.state?.from)
    // /admin/ is served by Django, not React: load it as a real page.
    if (target.startsWith('/admin')) window.location.assign(target)
    // New accounts land on the dashboard's welcome, unless they were heading
    // somewhere specific (e.g. a deal invitation link).
    else if (pending.purpose === 'verify_email') navigate(location.state?.from ? target : '/dashboard', { replace: true, state: { welcome: true } })
    else navigate(target, { replace: true })
  }

  const submit = async (value) => {
    if (submitting) return
    const digits = value.replace(/\D/g, '')
    if (digits.length !== 6) {
      setError('Enter all 6 digits of the code.')
      return
    }
    setSubmitting(true)
    setError('')
    setNotice('')
    try {
      await verifyCode(digits)
      finish()
    } catch (err) {
      const { formError, fieldErrors } = parseApiError(err)
      if (err.response?.data?.code === 'no_pending') {
        await cancelVerification()
        navigate('/login', { replace: true, state: { sessionEnded: true } })
        return
      }
      setError(fieldErrors.code || formError)
      setCode('')
      inputRef.current?.focus()
    } finally {
      setSubmitting(false)
    }
  }

  const handleChange = (e) => {
    // Keep digits only (and allow "123 456"), at most 6 of them.
    const digits = e.target.value.replace(/\D/g, '').slice(0, 6)
    setCode(digits)
    setError('')
    if (digits.length === 6) submit(digits) // typed or pasted the whole code
  }

  const resend = async () => {
    setResending(true)
    setError('')
    setNotice('')
    try {
      await resendCode()
      setCode('')
      setNotice('We have sent you a new code. Only the newest code works.')
      inputRef.current?.focus()
    } catch (err) {
      setError(parseApiError(err).formError)
    } finally {
      setResending(false)
    }
  }

  const startOver = async () => {
    await cancelVerification()
    navigate(pending.purpose === 'verify_email' ? '/register' : '/login', { replace: true })
  }

  return (
    <AuthLayout
      title={copy.title}
      subtitle={<>{copy.lead} <strong className="sd-code-email">{emailUser}@<wbr />{emailDomain}</strong>.</>}
      footer={<button type="button" className="btn btn-link p-0 align-baseline" onClick={startOver}>Use a different account</button>}
    >
      {pending.purpose === 'verify_email' && <StepIndicator steps={SIGNUP_STEPS} current={1} />}
      {pending.email_delivery === 'console' && (
        <FormAlert type="info">
          <strong>Email is not connected yet,</strong> so nothing is sent to a real inbox. The code is
          written to the server log: the terminal running Django locally, or the service's
          {' '}<strong>Logs</strong> tab on Render (search for <code>EMAIL NOT CONNECTED</code>).
        </FormAlert>
      )}
      <FormAlert type="success">{notice}</FormAlert>
      <FormAlert>{error}</FormAlert>

      <form onSubmit={(e) => { e.preventDefault(); submit(code) }} noValidate>
        <div className="sd-field">
          <label htmlFor="otp-code" className="form-label">6-digit code</label>
          <input
            ref={inputRef}
            id="otp-code"
            name="code"
            className={`form-control sd-code-input ${error ? 'is-invalid' : ''}`}
            value={code}
            onChange={handleChange}
            inputMode="numeric"
            autoComplete="one-time-code"
            pattern="[0-9]*"
            maxLength={7}
            placeholder="••••••"
            aria-invalid={error ? true : undefined}
            aria-describedby="otp-help"
            disabled={submitting}
          />
          <div id="otp-help" className="sd-field-help" aria-live="polite">
            {expiresIn > 0
              ? <>This code expires in <strong>{formatSeconds(expiresIn)}</strong>.</>
              : <>This code has expired or was already used. Request a new one below.</>}
          </div>
        </div>

        <SubmitButton loading={submitting} loadingText="Checking…" className="btn-lg w-100">
          {copy.button}
        </SubmitButton>
      </form>

      <div className="sd-code-resend">
        <span>Didn&apos;t get it? Check your spam folder, or</span>{' '}
        <button type="button" className="btn btn-link p-0 align-baseline" onClick={resend} disabled={resendIn > 0 || resending}>
          {resending ? 'sending…' : resendIn > 0 ? `resend in ${formatSeconds(resendIn)}` : 'send a new code'}
        </button>
      </div>
      <p className="sd-auth-legal">
        SafeDeal will never ask for this code by phone, SMS or chat. <Link to="/contact">Need help?</Link>
      </p>
    </AuthLayout>
  )
}
