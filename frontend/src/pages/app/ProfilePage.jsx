import { useState } from 'react'

import { changePassword, updateProfile } from '../../api/auth.js'
import FormAlert from '../../components/forms/FormAlert.jsx'
import FormField, { PasswordField } from '../../components/forms/FormField.jsx'
import PasswordRules from '../../components/forms/PasswordRules.jsx'
import SubmitButton from '../../components/forms/SubmitButton.jsx'
import { initials } from '../../components/layout/AppLayout.jsx'
import { useAuth } from '../../context/AuthContext.jsx'
import useForm from '../../hooks/useForm.js'
import usePageTitle from '../../hooks/usePageTitle.js'
import './profile.css'

const dateFormat = new Intl.DateTimeFormat('en-KE', { dateStyle: 'long' })
const dateTimeFormat = new Intl.DateTimeFormat('en-KE', { dateStyle: 'medium', timeStyle: 'short' })

function PersonalDetailsForm() {
  const { user, setUser } = useAuth()
  const [saved, setSaved] = useState(false)
  const form = useForm({
    first_name: user.first_name,
    last_name: user.last_name,
    phone_number: user.phone_number,
  })
  const { values, fieldErrors } = form

  const handleChange = (e) => {
    setSaved(false)
    form.handleChange(e)
  }

  const onSubmit = form.submit(async (data) => {
    const updated = await updateProfile(data)
    setUser(updated)
    setSaved(true)
  })

  return (
    <section className="sd-card sd-panel" aria-labelledby="details-title">
      <h2 id="details-title" className="sd-panel-title">Personal details</h2>
      {saved && <FormAlert type="success">Your details have been saved.</FormAlert>}
      <FormAlert>{form.formError}</FormAlert>
      <form onSubmit={onSubmit} noValidate>
        <div className="row g-3">
          <div className="col-sm-6">
            <FormField label="First name" name="first_name" autoComplete="given-name" required
              value={values.first_name} onChange={handleChange} error={fieldErrors.first_name} />
          </div>
          <div className="col-sm-6">
            <FormField label="Last name" name="last_name" autoComplete="family-name" required
              value={values.last_name} onChange={handleChange} error={fieldErrors.last_name} />
          </div>
        </div>
        <FormField label="Email address" name="email" type="email" value={user.email} readOnly
          help="Email changes need verification and will be available later." />
        <FormField label="Phone number" name="phone_number" type="tel" autoComplete="tel" optional
          placeholder="+254712345678"
          value={values.phone_number} onChange={handleChange} error={fieldErrors.phone_number} />
        <SubmitButton loading={form.submitting} loadingText="Saving…">Save changes</SubmitButton>
      </form>
    </section>
  )
}

function ChangePasswordForm() {
  const [done, setDone] = useState(false)
  const form = useForm({ current_password: '', new_password: '', confirm: '' })
  const { values, fieldErrors } = form

  const validate = (v) => {
    const errors = {}
    if (!v.current_password) errors.current_password = 'Enter your current password.'
    if (v.new_password.length < 10) errors.new_password = 'Use at least 10 characters.'
    if (v.new_password !== v.confirm) errors.confirm = 'Passwords do not match.'
    return errors
  }

  const onSubmit = form.submit(async (v) => {
    await changePassword(v.current_password, v.new_password)
    form.setValues({ current_password: '', new_password: '', confirm: '' })
    setDone(true)
  }, validate)

  return (
    <section className="sd-card sd-panel" aria-labelledby="password-title">
      <h2 id="password-title" className="sd-panel-title">Change password</h2>
      {done && <FormAlert type="success">Your password has been changed.</FormAlert>}
      <FormAlert>{form.formError}</FormAlert>
      <form onSubmit={onSubmit} noValidate>
        <PasswordField label="Current password" name="current_password" autoComplete="current-password" required
          value={values.current_password} onChange={(e) => { setDone(false); form.handleChange(e) }}
          error={fieldErrors.current_password} />
        <PasswordField label="New password" name="new_password" autoComplete="new-password" required
          value={values.new_password} onChange={form.handleChange} error={fieldErrors.new_password} />
        <PasswordField label="Confirm new password" name="confirm" autoComplete="new-password" required
          value={values.confirm} onChange={form.handleChange} error={fieldErrors.confirm} />
        <PasswordRules password={values.new_password} confirm={values.confirm} />
        <SubmitButton loading={form.submitting} loadingText="Updating…">Update password</SubmitButton>
      </form>
    </section>
  )
}

export default function ProfilePage() {
  usePageTitle('Profile')
  const { user } = useAuth()

  return (
    <>
      <div className="sd-page-header">
        <div>
          <h1>Profile</h1>
          <p>Manage your personal details and account security.</p>
        </div>
      </div>

      <div className="row g-3">
        <div className="col-xl-4">
          <section className="sd-card sd-panel sd-profile-summary" aria-label="Account summary">
            <span className="sd-avatar sd-avatar--lg">{initials(user)}</span>
            <h2>{user.full_name}</h2>
            <p className="text-secondary mb-3">{user.email}</p>
            <dl className="sd-profile-facts">
              <div>
                <dt>Member since</dt>
                <dd>{dateFormat.format(new Date(user.date_joined))}</dd>
              </div>
              <div>
                <dt>Last login</dt>
                <dd>{user.last_login ? dateTimeFormat.format(new Date(user.last_login)) : '—'}</dd>
              </div>
              <div>
                <dt>Phone</dt>
                <dd>{user.phone_number || 'Not added'}</dd>
              </div>
            </dl>
          </section>
        </div>
        <div className="col-xl-8 d-flex flex-column gap-3">
          <PersonalDetailsForm />
          <ChangePasswordForm />
        </div>
      </div>
    </>
  )
}
