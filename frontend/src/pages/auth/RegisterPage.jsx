import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom'

import FormAlert from '../../components/forms/FormAlert.jsx'
import FormField, { PasswordField } from '../../components/forms/FormField.jsx'
import GoogleSignIn from '../../components/forms/GoogleSignIn.jsx'
import PasswordRules from '../../components/forms/PasswordRules.jsx'
import PasswordStrength from '../../components/forms/PasswordStrength.jsx'
import RolePicker from '../../components/forms/RolePicker.jsx'
import StepIndicator, { SIGNUP_STEPS } from '../../components/forms/StepIndicator.jsx'
import SubmitButton from '../../components/forms/SubmitButton.jsx'
import AuthLayout from '../../components/layout/AuthLayout.jsx'
import { ROLES } from '../../constants/roles.js'
import { rememberedReferral } from '../../utils/referral.js'
import { useAuth } from '../../context/AuthContext.jsx'
import useForm from '../../hooks/useForm.js'
import usePageTitle from '../../hooks/usePageTitle.js'
import { phoneError } from '../../utils/phone.js'
import { safeRedirect } from './redirects.js'

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

/**
 * Checks run in the browser while typing, for quick feedback. The server runs
 * its own (stricter) checks on submit: duplicate email/phone, common
 * passwords, passwords too similar to your name…
 * Defined outside the component so it is the same function on every render.
 */
function validate(values) {
  return {
    role: values.role ? '' : 'Choose how you will use SafeDeal.',
    first_name: values.first_name.trim() ? '' : 'Enter your first name.',
    last_name: values.last_name.trim() ? '' : 'Enter your last name.',
    email: !values.email.trim()
      ? 'Enter your email address.'
      : EMAIL.test(values.email.trim()) ? '' : 'Enter a valid email address, e.g. name@example.com.',
    phone_number: phoneError(values.phone_number),
    password: values.password.length >= 10 ? '' : 'Use at least 10 characters.',
    password_confirm: !values.password_confirm
      ? 'Type your password again.'
      : values.password === values.password_confirm ? '' : 'Passwords do not match.',
  }
}

export default function RegisterPage() {
  usePageTitle('Create your account')
  const { register } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  // "Sign up as a seller" etc. link here with ?role=seller: pre-select it.
  // Only the real role values are accepted; anything else is ignored, and
  // the person can still change their choice before submitting.
  const [params] = useSearchParams()
  const roleFromLink = ROLES.some((r) => r.value === params.get('role')) ? params.get('role') : ''
  const form = useForm({
    role: roleFromLink,
    first_name: '',
    last_name: '',
    email: '',
    phone_number: '',
    password: '',
    password_confirm: '',
  }, { validate })
  const { values, fieldErrors, handleChange, handleBlur, isValid } = form

  // Shared props for each text field: value, live checks, error and tick.
  const field = (name) => ({
    name,
    value: values[name],
    onChange: handleChange,
    onBlur: handleBlur,
    error: fieldErrors[name],
    valid: isValid(name),
  })

  const onSubmit = form.submit(async (data) => {
    // Who invited them: ?ref= in the address, or the invite/deal link they
    // opened earlier in this visit (remembered by utils/referral.js).
    const referralCode = params.get('ref') || rememberedReferral()
    await register(referralCode ? { ...data, referral_code: referralCode } : data) // a code has been emailed
    navigate('/verify', { state: { from: location.state?.from } })
  })

  return (
    <AuthLayout
      title="Create your account"
      subtitle="Tell us who you are and how you will use SafeDeal."
      footer={<>Already have an account? <Link to="/login" state={{ from: location.state?.from }}>Log in</Link></>}
    >
      <StepIndicator steps={SIGNUP_STEPS} current={0} />
      <GoogleSignIn from={safeRedirect(location.state?.from)} role={values.role} text="signup_with" />
      <FormAlert>{form.formError}</FormAlert>

      <form onSubmit={onSubmit} noValidate>
        <RolePicker value={values.role} onChange={handleChange} error={fieldErrors.role} />
        <div className="sd-auth-row">
          <FormField label="First name" autoComplete="given-name" required {...field('first_name')} />
          <FormField label="Last name" autoComplete="family-name" required {...field('last_name')} />
        </div>
        <FormField label="Email address" type="email" autoComplete="email" required
          help="We send a code here to confirm it is yours." {...field('email')} />
        <FormField label="Phone number" type="tel" autoComplete="tel" required
          inputMode="tel" placeholder="0712 345 678"
          help="Kenyan numbers can start with 07 or 01. Outside Kenya, start with + and your country code."
          {...field('phone_number')} />
        <PasswordField label="Password" autoComplete="new-password" required {...field('password')} />
        <PasswordStrength
          password={values.password}
          personal={[values.first_name, values.last_name, values.email]}
        />
        <PasswordField label="Confirm password" autoComplete="new-password" required {...field('password_confirm')} />
        <PasswordRules password={values.password} confirm={values.password_confirm} />

        <SubmitButton loading={form.submitting} loadingText="Creating your account…" className="btn-lg w-100 sd-btn-animated">
          Create account <i className="bi bi-arrow-right ms-1 sd-btn-arrow" aria-hidden="true" />
        </SubmitButton>
        <p className="sd-auth-legal">
          By creating an account you agree to our <Link to="/terms">Terms of Service</Link> and{' '}
          <Link to="/privacy">Privacy Policy</Link>.
        </p>
      </form>
    </AuthLayout>
  )
}
