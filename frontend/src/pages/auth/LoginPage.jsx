import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom'

import FormAlert from '../../components/forms/FormAlert.jsx'
import FormField, { PasswordField } from '../../components/forms/FormField.jsx'
import GoogleSignIn from '../../components/forms/GoogleSignIn.jsx'
import SubmitButton from '../../components/forms/SubmitButton.jsx'
import AuthLayout from '../../components/layout/AuthLayout.jsx'
import { useAuth } from '../../context/AuthContext.jsx'
import useForm from '../../hooks/useForm.js'
import usePageTitle from '../../hooks/usePageTitle.js'
import { safeRedirect } from './redirects.js'

export default function LoginPage() {
  usePageTitle('Log in')
  const { login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [params] = useSearchParams()
  const form = useForm({ email: '', password: '' })
  // Where to go after the code: the page they were heading to, or ?next=
  // (the Django admin sends staff here as /login?next=/admin/).
  const from = safeRedirect(location.state?.from ?? params.get('next'))

  const onSubmit = form.submit(async ({ email, password }) => {
    await login(email, password) // password OK; a code has been emailed
    navigate('/verify', { state: { from } })
  })

  return (
    <AuthLayout
      title="Welcome back"
      subtitle="Log in to view and manage your transactions."
      footer={<>New to SafeDeal? <Link to="/register" state={{ from: location.state?.from }}>Create an account</Link></>}
    >
      {location.state?.sessionEnded && (
        <FormAlert type="warning">Your sign-in took too long, so we stopped it for your security. Please log in again.</FormAlert>
      )}
      {location.state?.passwordReset && (
        <FormAlert type="success">Your password has been reset. Log in with your new password.</FormAlert>
      )}
      <GoogleSignIn from={from} />
      <FormAlert>{form.formError}</FormAlert>

      <form onSubmit={onSubmit} noValidate>
        <FormField
          label="Email address"
          name="email"
          type="email"
          autoComplete="email"
          required
          autoFocus
          value={form.values.email}
          onChange={form.handleChange}
          error={form.fieldErrors.email}
        />
        <PasswordField
          label="Password"
          name="password"
          autoComplete="current-password"
          required
          value={form.values.password}
          onChange={form.handleChange}
          error={form.fieldErrors.password}
        />
        <div className="sd-auth-inline">
          <Link to="/forgot-password">Forgot your password?</Link>
        </div>
        <SubmitButton loading={form.submitting} loadingText="Checking…" className="btn-lg w-100">
          Log in
        </SubmitButton>
      </form>
    </AuthLayout>
  )
}
