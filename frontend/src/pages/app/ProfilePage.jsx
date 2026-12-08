import { changePassword, updateProfile } from '../../api/auth.js'
import FormAlert from '../../components/forms/FormAlert.jsx'
import FormField, { PasswordField } from '../../components/forms/FormField.jsx'
import PasswordRules from '../../components/forms/PasswordRules.jsx'
import RolePicker from '../../components/forms/RolePicker.jsx'
import SubmitButton from '../../components/forms/SubmitButton.jsx'
import { initials } from '../../components/layout/AppLayout.jsx'
import { useAuth } from '../../context/AuthContext.jsx'
import { useToast } from '../../context/ToastContext.jsx'
import useForm from '../../hooks/useForm.js'
import usePageTitle from '../../hooks/usePageTitle.js'
import { phoneError } from '../../utils/phone.js'
import './profile.css'

const dateFormat = new Intl.DateTimeFormat('en-KE', { dateStyle: 'long' })
const dateTimeFormat = new Intl.DateTimeFormat('en-KE', { dateStyle: 'medium', timeStyle: 'short' })

function PersonalDetailsForm() {
  const { user, setUser } = useAuth()
  const toast = useToast()
  const form = useForm({
    first_name: user.first_name,
    last_name: user.last_name,
    phone_number: user.phone_number ?? '',
    role: user.role,
  })
  // Accounts from before roles existed choose one here, once.
  const choosingRole = !user.role
  const { values, fieldErrors } = form
  const handleChange = form.handleChange

  const onSubmit = form.submit(async ({ role, ...details }) => {
    // Only send the role while it is still unset; the server refuses changes anyway.
    const updated = await updateProfile(choosingRole && role ? { ...details, role } : details)
    setUser(updated)
    // Only reached when the server accepted the change; errors stay on the page.
    toast.success('Your details have been saved.')
  }, (data) => {
    const errors = {}
    const phone = phoneError(data.phone_number)
    if (phone) errors.phone_number = phone
    return errors
  })

  return (
    <section className="sd-card sd-panel" aria-labelledby="details-title">
      <h2 id="details-title" className="sd-panel-title">Personal details</h2>
      <FormAlert>{form.formError}</FormAlert>
      <form onSubmit={onSubmit} noValidate>
        {choosingRole && (
          <RolePicker value={values.role} onChange={handleChange} error={fieldErrors.role}
            legend="Choose your role (you can only do this once)" />
        )}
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
        <FormField label="Phone number" name="phone_number" type="tel" autoComplete="tel" required
          inputMode="tel" placeholder="0712 345 678"
          value={values.phone_number} onChange={handleChange} error={fieldErrors.phone_number} />
        <SubmitButton loading={form.submitting} loadingText="Saving…">Save changes</SubmitButton>
      </form>
    </section>
  )
}

function ChangePasswordForm() {
  const toast = useToast()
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
    toast.success('Your password has been changed.')
  }, validate)

  return (
    <section className="sd-card sd-panel" aria-labelledby="password-title">
      <h2 id="password-title" className="sd-panel-title">Change password</h2>
      <FormAlert>{form.formError}</FormAlert>
      <form onSubmit={onSubmit} noValidate>
        <PasswordField label="Current password" name="current_password" autoComplete="current-password" required
          value={values.current_password} onChange={form.handleChange}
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
                <dt>Role</dt>
                <dd>{user.role_label || 'Not chosen yet'}</dd>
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
