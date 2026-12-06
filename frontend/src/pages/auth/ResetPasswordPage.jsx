import { Link, useNavigate, useParams } from 'react-router-dom'

import { confirmPasswordReset } from '../../api/auth.js'
import FormAlert from '../../components/forms/FormAlert.jsx'
import { PasswordField } from '../../components/forms/FormField.jsx'
import PasswordRules from '../../components/forms/PasswordRules.jsx'
import SubmitButton from '../../components/forms/SubmitButton.jsx'
import AuthLayout from '../../components/layout/AuthLayout.jsx'
import useForm from '../../hooks/useForm.js'
import usePageTitle from '../../hooks/usePageTitle.js'

function validate(values) {
  const errors = {}
  if (values.new_password.length < 10) errors.new_password = 'Use at least 10 characters.'
  if (values.new_password !== values.confirm) errors.confirm = 'Passwords do not match.'
  return errors
}

export default function ResetPasswordPage() {
  usePageTitle('Choose a new password')
  const { uid, token } = useParams()
  const navigate = useNavigate()
  const form = useForm({ new_password: '', confirm: '' })

  const onSubmit = form.submit(async ({ new_password }) => {
    await confirmPasswordReset(uid, token, new_password)
    navigate('/login', { replace: true, state: { passwordReset: true } })
  }, validate)

  return (
    <AuthLayout
      title="Choose a new password"
      subtitle="Pick a strong password you have not used on SafeDeal before."
      footer={<Link to="/forgot-password">Need a new reset link?</Link>}
    >
      <FormAlert>{form.formError}</FormAlert>
      <form onSubmit={onSubmit} noValidate>
        <PasswordField label="New password" name="new_password" autoComplete="new-password" required autoFocus
          value={form.values.new_password} onChange={form.handleChange} error={form.fieldErrors.new_password} />
        <PasswordField label="Confirm new password" name="confirm" autoComplete="new-password" required
          value={form.values.confirm} onChange={form.handleChange} error={form.fieldErrors.confirm} />
        <PasswordRules password={form.values.new_password} confirm={form.values.confirm} />
        <SubmitButton loading={form.submitting} loadingText="Saving…" className="btn-lg w-100">
          Reset password
        </SubmitButton>
      </form>
    </AuthLayout>
  )
}
