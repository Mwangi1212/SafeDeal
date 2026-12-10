import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'

import { completeGoogleSignup, fetchGoogleSignup } from '../../api/auth.js'
import FormAlert from '../../components/forms/FormAlert.jsx'
import FormField from '../../components/forms/FormField.jsx'
import RolePicker from '../../components/forms/RolePicker.jsx'
import SubmitButton from '../../components/forms/SubmitButton.jsx'
import AuthLayout from '../../components/layout/AuthLayout.jsx'
import { ROLES } from '../../constants/roles.js'
import { useAuth } from '../../context/AuthContext.jsx'
import useForm from '../../hooks/useForm.js'
import usePageTitle from '../../hooks/usePageTitle.js'
import { phoneError } from '../../utils/phone.js'
import { safeRedirect } from './redirects.js'

/**
 * Last step for someone new who chose "Continue with Google". Google told us
 * their name and (verified) email; SafeDeal also needs their role and phone
 * number. No password and no emailed code: they sign in with Google.
 */

function validate(values) {
  return {
    role: values.role ? '' : 'Choose how you will use SafeDeal.',
    first_name: values.first_name.trim() ? '' : 'Enter your first name.',
    last_name: values.last_name.trim() ? '' : 'Enter your last name.',
    phone_number: phoneError(values.phone_number),
  }
}

export default function GoogleSignupPage() {
  usePageTitle('Finish creating your account')
  const { signedInWith } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const from = safeRedirect(location.state?.from)
  const presetRole = ROLES.some((r) => r.value === location.state?.role) ? location.state.role : ''
  const [profile, setProfile] = useState(null)
  const [expired, setExpired] = useState(false)

  const form = useForm({ role: presetRole, first_name: '', last_name: '', phone_number: '' }, { validate })
  const { values, fieldErrors, handleChange, handleBlur, isValid, setValues } = form

  useEffect(() => {
    fetchGoogleSignup()
      .then((p) => {
        setProfile(p)
        setValues((v) => ({ ...v, first_name: v.first_name || p.first_name, last_name: v.last_name || p.last_name }))
      })
      .catch(() => setExpired(true))
  }, [setValues])

  const field = (name) => ({
    name, value: values[name], onChange: handleChange, onBlur: handleBlur, error: fieldErrors[name], valid: isValid(name),
  })

  const onSubmit = form.submit(async (data) => {
    const user = await completeGoogleSignup(data)
    signedInWith(user)
    navigate(location.state?.from ? from : '/dashboard', { replace: true, state: { welcome: true } })
  })

  if (expired) {
    return (
      <AuthLayout title="Let's start again" subtitle="Your Google sign-up timed out, or was already finished."
        footer={<>Already have an account? <Link to="/login">Log in</Link></>}>
        <Link to="/register" className="btn btn-primary btn-lg w-100">Back to sign up</Link>
      </AuthLayout>
    )
  }

  return (
    <AuthLayout
      title="Almost done"
      subtitle="Google confirmed your email. Tell us how you will use SafeDeal and how to reach you."
      footer={<>Not you? <Link to="/register">Use a different account</Link></>}
    >
      {profile && (
        <p className="sd-google-who">
          <i className="bi bi-patch-check-fill" aria-hidden="true" />
          <span>Signing up as <strong>{profile.email}</strong></span>
        </p>
      )}
      <FormAlert>{form.formError}</FormAlert>

      <form onSubmit={onSubmit} noValidate>
        <RolePicker value={values.role} onChange={handleChange} error={fieldErrors.role} />
        <div className="sd-auth-row">
          <FormField label="First name" autoComplete="given-name" required {...field('first_name')} />
          <FormField label="Last name" autoComplete="family-name" required {...field('last_name')} />
        </div>
        <FormField label="Phone number" type="tel" autoComplete="tel" required inputMode="tel"
          placeholder="0712 345 678"
          help="Kenyan numbers can start with 07 or 01. Outside Kenya, start with + and your country code."
          {...field('phone_number')} />
        <SubmitButton loading={form.submitting} loadingText="Creating your account…" className="btn-lg w-100">
          Create account
        </SubmitButton>
        <p className="sd-auth-legal">
          By creating an account you agree to our <Link to="/terms">Terms of Service</Link> and{' '}
          <Link to="/privacy">Privacy Policy</Link>.
        </p>
      </form>
    </AuthLayout>
  )
}
