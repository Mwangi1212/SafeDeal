import { Link, useNavigate } from 'react-router-dom'

import FormAlert from '../../components/forms/FormAlert.jsx'
import FormField, { PasswordField } from '../../components/forms/FormField.jsx'
import PasswordRules from '../../components/forms/PasswordRules.jsx'
import SubmitButton from '../../components/forms/SubmitButton.jsx'
import AuthLayout from '../../components/layout/AuthLayout.jsx'
import { useAuth } from '../../context/AuthContext.jsx'
import useForm from '../../hooks/useForm.js'
import usePageTitle from '../../hooks/usePageTitle.js'

function validate(values) {
  const errors = {}
  if (!values.first_name.trim()) errors.first_name = 'Enter your first name.'
  if (!values.last_name.trim()) errors.last_name = 'Enter your last name.'
  if (!values.email.trim()) errors.email = 'Enter your email address.'
  if (values.password.length < 10) errors.password = 'Use at least 10 characters.'
  if (values.password !== values.password_confirm) errors.password_confirm = 'Passwords do not match.'
  return errors
}

export default function RegisterPage() {
  usePageTitle('Create your account')
  const { register } = useAuth()
  const navigate = useNavigate()
  const form = useForm({
    first_name: '',
    last_name: '',
    email: '',
    phone_number: '',
    password: '',
    password_confirm: '',
  })
  const { values, fieldErrors, handleChange } = form

  const onSubmit = form.submit(async (data) => {
    await register(data)
    navigate('/dashboard', { replace: true, state: { welcome: true } })
  }, validate)

  return (
    <AuthLayout
      title="Create your account"
      subtitle="One account lets you buy and sell safely."
      footer={<>Already have an account? <Link to="/login">Log in</Link></>}
    >
      <FormAlert>{form.formError}</FormAlert>

      <form onSubmit={onSubmit} noValidate>
        <div className="sd-auth-row">
          <FormField label="First name" name="first_name" autoComplete="given-name" required autoFocus
            value={values.first_name} onChange={handleChange} error={fieldErrors.first_name} />
          <FormField label="Last name" name="last_name" autoComplete="family-name" required
            value={values.last_name} onChange={handleChange} error={fieldErrors.last_name} />
        </div>
        <FormField label="Email address" name="email" type="email" autoComplete="email" required
          value={values.email} onChange={handleChange} error={fieldErrors.email} />
        <FormField label="Phone number" name="phone_number" type="tel" autoComplete="tel" optional
          placeholder="+254712345678" help="Used for transaction updates. Include your country code."
          value={values.phone_number} onChange={handleChange} error={fieldErrors.phone_number} />
        <PasswordField label="Password" name="password" autoComplete="new-password" required
          value={values.password} onChange={handleChange} error={fieldErrors.password} />
        <PasswordField label="Confirm password" name="password_confirm" autoComplete="new-password" required
          value={values.password_confirm} onChange={handleChange} error={fieldErrors.password_confirm} />
        <PasswordRules password={values.password} confirm={values.password_confirm} />

        <SubmitButton loading={form.submitting} loadingText="Creating account…" className="btn-lg w-100">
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
