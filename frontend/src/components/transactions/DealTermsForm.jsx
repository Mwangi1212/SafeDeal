import { useState } from 'react'

import { parseApiError } from '../../api/errors.js'
import FormAlert from '../forms/FormAlert.jsx'
import FormField from '../forms/FormField.jsx'
import SubmitButton from '../forms/SubmitButton.jsx'
import TextAreaField from '../forms/TextAreaField.jsx'
import useForm from '../../hooks/useForm.js'
import { feeQuote, formatKES } from '../../utils/format.js'
import { FeeBreakdown } from './DealParts.jsx'
import './transactions.css'

/**
 * A deal's terms, in two steps: fill in, then review and confirm. Used by
 * "New transaction" and by the page a buyer reaches from a seller's or
 * agent's personal link.
 *
 *   rules        from GET /api/transactions/rules/ (fee %, limits, deadlines)
 *   onCreate     async (values) => creates the deal; errors are shown on the form
 *   withSeller   true for buyers: adds the Seller Details section
 *   highlight    'buyer' | 'seller' | null: whose total to mark "You"
 *
 * The buyer always pays SafeDeal's fee; the server calculates and stores it.
 */
export default function DealTermsForm({ rules, onCreate, withSeller = false, highlight, submitLabel, heading = 'The deal' }) {
  const form = useForm({
    title: '', description: '', amount: '', dispatch_days: '3', delivery_notes: '',
    seller_name: '', seller_email: '', seller_phone: '',
  })
  const { values, fieldErrors } = form
  const [step, setStep] = useState('edit')
  const [sending, setSending] = useState(false)

  const validate = (v) => {
    const errors = {}
    if (!v.title.trim()) errors.title = 'Say what is being sold.'
    if (!v.description.trim()) errors.description = 'Describe the item: condition, model, anything agreed.'
    const amount = Number(v.amount)
    if (!v.amount || !Number.isFinite(amount)) errors.amount = 'Enter the price, for example 2500.'
    else if (!Number.isInteger(amount)) errors.amount = 'Enter the price in whole shillings.'
    else if (amount < Number(rules.min_amount) || amount > Number(rules.max_amount)) {
      errors.amount = `The price must be between ${formatKES(rules.min_amount)} and ${formatKES(rules.max_amount)}.`
    }
    if (withSeller) {
      if (!v.seller_name.trim()) errors.seller_name = "Enter the seller's full name."
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v.seller_email.trim())) errors.seller_email = "Enter the seller's email address."
    }
    return errors
  }

  // Step 1 -> 2: check the fields, then show the review.
  const toReview = form.submit(async () => {
    setStep('review')
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }, validate)

  // Step 2: create the deal. Problems send the person back to the form.
  const confirm = async () => {
    setSending(true)
    form.setFormError('')
    try {
      const data = { ...values, dispatch_days: Number(values.dispatch_days) }
      if (!withSeller) { delete data.seller_name; delete data.seller_email; delete data.seller_phone }
      await onCreate(data)
    } catch (error) {
      const parsed = parseApiError(error)
      form.setFormError(parsed.formError || Object.values(parsed.fieldErrors)[0] || 'Something went wrong. Please try again.')
      setStep('edit')
      setSending(false)
    }
  }

  const quote = feeQuote(values.amount, rules.fee_percent, 'buyer')
  const days = Array.from({ length: rules.dispatch_days_max - rules.dispatch_days_min + 1 }, (_, i) => rules.dispatch_days_min + i)
  const dayWord = (d) => `${d} ${Number(d) === 1 ? 'day' : 'days'}`

  if (step === 'review') {
    return (
      <div className="row g-3">
        <div className="col-lg-7">
          <section className="sd-card sd-panel sd-review" aria-labelledby="review-title">
            <p className="sd-review__step">Step 2 of 2</p>
            <h2 id="review-title" className="sd-panel-title">Check everything before you send it</h2>
            <dl className="sd-review__list">
              <div><dt>Item</dt><dd>{values.title}</dd></div>
              <div><dt>Description</dt><dd className="sd-description">{values.description}</dd></div>
              <div><dt>Seller dispatches within</dt><dd>{dayWord(values.dispatch_days)} of payment</dd></div>
              {values.delivery_notes && <div><dt>Delivery</dt><dd>{values.delivery_notes}</dd></div>}
            </dl>
            {withSeller && (
              <>
                <h3 className="sd-review__sub">Seller</h3>
                <dl className="sd-review__list">
                  <div><dt>Name</dt><dd>{values.seller_name}</dd></div>
                  <div><dt>Email</dt><dd>{values.seller_email}</dd></div>
                  {values.seller_phone && <div><dt>Phone</dt><dd>{values.seller_phone}</dd></div>}
                </dl>
                <p className="sd-field-help mb-0">We&apos;ll email {values.seller_name.split(' ')[0]} a secure link to accept the deal.</p>
              </>
            )}
            <div className="sd-review__actions">
              <button type="button" className="btn btn-outline-primary" onClick={() => setStep('edit')} disabled={sending}>
                <i className="bi bi-arrow-left me-1" aria-hidden="true" />Edit
              </button>
              <button type="button" className="btn btn-primary" onClick={confirm} disabled={sending}>
                {sending ? 'Sending…' : submitLabel}
              </button>
            </div>
          </section>
        </div>
        <div className="col-lg-5">
          <aside className="sd-card sd-panel sd-quote" aria-label="Price">
            <h2 className="sd-panel-title">Price</h2>
            <FeeBreakdown amount={values.amount} fees={quote} feePercent={rules.fee_percent} highlight={highlight} />
          </aside>
        </div>
      </div>
    )
  }

  return (
    <form onSubmit={toReview} noValidate className="row g-3">
      <div className="col-lg-7 d-flex flex-column gap-3">
        <section className="sd-card sd-panel">
          <h2 className="sd-panel-title">{heading}</h2>
          <FormAlert>{form.formError}</FormAlert>
          <FormField label="What is being sold?" name="title" maxLength={120} required
            placeholder="e.g. iPhone 13, 128 GB, blue"
            value={values.title} onChange={form.handleChange} error={fieldErrors.title} />
          <TextAreaField label="Description" name="description" rows={4} maxLength={2000} required
            placeholder="Condition, model, what is included, anything you have agreed."
            help="Both sides see this. Be specific."
            value={values.description} onChange={form.handleChange} error={fieldErrors.description} />
          <FormField label="Price (KES)" name="amount" type="number" inputMode="numeric" min={rules.min_amount}
            max={rules.max_amount} step="1" required
            help={`Between ${formatKES(rules.min_amount)} and ${formatKES(rules.max_amount)}.`}
            value={values.amount} onChange={form.handleChange} error={fieldErrors.amount} />
          <div className="sd-field">
            <label htmlFor="dispatch_days" className="form-label">Seller dispatches within</label>
            <select id="dispatch_days" name="dispatch_days" className="form-select" value={values.dispatch_days}
              onChange={form.handleChange}>
              {days.map((d) => <option key={d} value={d}>{dayWord(d)}</option>)}
            </select>
          </div>
          <TextAreaField label="Delivery details" name="delivery_notes" rows={2} maxLength={500} optional
            placeholder="e.g. G4S to Nakuru, or collection in Westlands"
            value={values.delivery_notes} onChange={form.handleChange} error={fieldErrors.delivery_notes} />
        </section>

        {withSeller && (
          <section className="sd-card sd-panel" aria-labelledby="seller-details-title">
            <h2 id="seller-details-title" className="sd-panel-title">Seller details</h2>
            <p className="sd-field-help mb-3">We&apos;ll email the seller a secure link to accept the deal.</p>
            <FormField label="Seller's full name" name="seller_name" maxLength={150} required autoComplete="off"
              value={values.seller_name} onChange={form.handleChange} error={fieldErrors.seller_name} />
            <FormField label="Seller's email address" name="seller_email" type="email" maxLength={254} required
              autoComplete="off" help="Only someone signed in with this email can accept."
              value={values.seller_email} onChange={form.handleChange} error={fieldErrors.seller_email} />
            <FormField label="Seller's phone number" name="seller_phone" type="tel" inputMode="tel" maxLength={30}
              optional autoComplete="off" placeholder="0712 345 678"
              value={values.seller_phone} onChange={form.handleChange} error={fieldErrors.seller_phone} />
          </section>
        )}

        <SubmitButton className="w-100">Review the deal <i className="bi bi-arrow-right ms-1" aria-hidden="true" /></SubmitButton>
      </div>

      <div className="col-lg-5">
        <aside className="sd-card sd-panel sd-quote" aria-live="polite" aria-label="Price">
          <h2 className="sd-panel-title">Price</h2>
          {quote
            ? <FeeBreakdown amount={values.amount} fees={quote} feePercent={rules.fee_percent} highlight={highlight} />
            : <p className="text-secondary mb-0">Enter a price to see the total.</p>}
          {rules.payment_mode === 'simulated' && (
            <p className="sd-demo-note">Test mode: no real money moves.</p>
          )}
        </aside>
      </div>
    </form>
  )
}
