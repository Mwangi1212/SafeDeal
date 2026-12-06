import { Link, useLocation, useNavigate } from 'react-router-dom'

import FormAlert from '../../components/forms/FormAlert.jsx'
import FormField, { PasswordField } from '../../components/forms/FormField.jsx'
import SubmitButton from '../../components/forms/SubmitButton.jsx'
import AuthLayout from '../../components/layout/AuthLayout.jsx'
import { useAuth } from '../../context/AuthContext.jsx'
import useForm from '../../hooks/useForm.js'
import usePageTitle from '../../hooks/usePageTitle.js'

/** Only send users back to paths inside this app (prevents open redirects). */
function safeRedirect(path) {
  return typeof path === 'string' && path.startsWith('/') && !path.startsWith('//') ? path : '/dashboard'
}

export default function LoginPage() {
  usePageTitle('Log in')
  const { login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const form = useForm({ email: '', password: '' })

  const onSubmit = form.submit(async ({ email, password }) => {
    await login(email, password)
    navigate(safeRedirect(location.state?.from), { replace: true })
  })

  return (
    <AuthLayout
      title="Welcome back"
      subtitle="Log in to view and manage your transactions."
      footer={<>New to SafeDeal? <Link to="/register">Create an account</Link></>}
    >
      {location.state?.passwordReset && (
        <FormAlert type="success">Your password has been reset. Log in with your new password.</FormAlert>
      )}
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
        <SubmitButton loading={form.submitting} loadingText="Logging in…" className="btn-lg w-100">
          Log in
        </SubmitButton>
      </form>
    </AuthLayout>
  )
}
