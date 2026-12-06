import { useState } from 'react'
import { Link } from 'react-router-dom'

import { requestPasswordReset } from '../../api/auth.js'
import FormAlert from '../../components/forms/FormAlert.jsx'
import FormField from '../../components/forms/FormField.jsx'
import SubmitButton from '../../components/forms/SubmitButton.jsx'
import AuthLayout from '../../components/layout/AuthLayout.jsx'
import useForm from '../../hooks/useForm.js'
import usePageTitle from '../../hooks/usePageTitle.js'

export default function ForgotPasswordPage() {
  usePageTitle('Reset your password')
  const [sentMessage, setSentMessage] = useState('')
  const form = useForm({ email: '' })

  const onSubmit = form.submit(async ({ email }) => {
    const res = await requestPasswordReset(email)
    setSentMessage(res.detail)
  })

  return (
    <AuthLayout
      title="Forgot your password?"
      subtitle="Enter the email you signed up with and we will send you a link to choose a new password."
      footer={<Link to="/login"><i className="bi bi-arrow-left me-1" aria-hidden="true" />Back to log in</Link>}
    >
      {sentMessage ? (
        <FormAlert type="success">
          {sentMessage} The link expires in one hour. Check your spam folder if it does not arrive.
        </FormAlert>
      ) : (
        <>
          <FormAlert>{form.formError}</FormAlert>
          <form onSubmit={onSubmit} noValidate>
            <FormField label="Email address" name="email" type="email" autoComplete="email" required autoFocus
              value={form.values.email} onChange={form.handleChange} error={form.fieldErrors.email} />
            <SubmitButton loading={form.submitting} loadingText="Sending…" className="btn-lg w-100">
              Send reset link
            </SubmitButton>
          </form>
        </>
      )}
    </AuthLayout>
  )
}
