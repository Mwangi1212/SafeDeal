import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { parseApiError } from '../../api/errors.js'
import { createDeal, fetchRules } from '../../api/transactions.js'
import FormAlert from '../../components/forms/FormAlert.jsx'
import FormField from '../../components/forms/FormField.jsx'
import SubmitButton from '../../components/forms/SubmitButton.jsx'
import TextAreaField from '../../components/forms/TextAreaField.jsx'
import { FeeBreakdown } from '../../components/transactions/DealParts.jsx'
import EmptyState from '../../components/ui/EmptyState.jsx'
import { LoadingRegion, SkeletonText } from '../../components/ui/Skeleton.jsx'
import { useAuth } from '../../context/AuthContext.jsx'
import useForm from '../../hooks/useForm.js'
import usePageTitle from '../../hooks/usePageTitle.js'
import { feeQuote, formatKES } from '../../utils/format.js'
import '../../components/transactions/transactions.css'

/** Who pays the fee: three radio buttons shown as a segmented choice. */
function FeePayerChoice({ options, value, onChange, error }) {
  return (
    <fieldset className="sd-field sd-choice" aria-describedby={error ? 'fee-payer-error' : undefined}>
      <legend className="form-label">Who pays the SafeDeal fee?</legend>
      <div className="sd-choice__options">
        {options.map((o) => (
          <label key={o.value} className={`sd-choice__option ${value === o.value ? 'is-selected' : ''}`}>
            <input type="radio" name="fee_payer" value={o.value} checked={value === o.value} onChange={onChange}
              className="visually-hidden" />
            {o.label}
          </label>
        ))}
      </div>
      {error && <div id="fee-payer-error" className="sd-field-error"><i className="bi bi-exclamation-circle" aria-hidden="true" /> {error}</div>}
    </fieldset>
  )
}

/** Why this user can't create a deal yet (as a message block), or null. */
function gateFor(user) {
  if (!user?.role) {
    return (
      <EmptyState icon="person-gear" title="Choose your role first" className="sd-card"
        action={<Link to="/profile" className="btn btn-primary">Go to your profile</Link>}>
        Tell us whether you buy, sell or arrange deals as an agent before creating a deal.
      </EmptyState>
    )
  }
  return null
}

export default function NewTransactionPage() {
  usePageTitle('New transaction')
  const { user } = useAuth()
  const navigate = useNavigate()
  const [rules, setRules] = useState(null)
  const [loadError, setLoadError] = useState('')

  const isAgent = user?.role === 'agent'
  const mySide = user?.role === 'buyer' ? 'buyer' : user?.role === 'seller' ? 'seller' : null
  const otherSide = mySide === 'seller' ? 'buyer' : 'seller'
  const form = useForm({
    title: '', description: '', amount: '', fee_payer: 'buyer', dispatch_days: '3', delivery_notes: '',
  })
  const { values, fieldErrors } = form

  useEffect(() => {
    fetchRules().then(setRules).catch((err) => setLoadError(parseApiError(err).formError))
  }, [])

  const gate = gateFor(user)
  if (gate) {
    return (
      <>
        <div className="sd-page-header"><div><h1>New transaction</h1></div></div>
        {gate}
      </>
    )
  }

  const validate = (v) => {
    const errors = {}
    if (!v.title.trim()) errors.title = 'Say what is being sold.'
    if (!v.description.trim()) errors.description = 'Describe the item: condition, model, anything agreed.'
    const amount = Number(v.amount)
    if (!v.amount || !Number.isFinite(amount)) errors.amount = 'Enter the price, for example 2500.'
    else if (!Number.isInteger(amount)) errors.amount = 'Enter the price in whole shillings: M-Pesa does not handle cents.'
    else if (rules && (amount < Number(rules.min_amount) || amount > Number(rules.max_amount))) {
      errors.amount = `The price must be between ${formatKES(rules.min_amount)} and ${formatKES(rules.max_amount)}.`
    }
    return errors
  }

  const onSubmit = form.submit(async (v) => {
    const deal = await createDeal({ ...v, dispatch_days: Number(v.dispatch_days) })
    navigate(`/transactions/${deal.reference}`, { state: { created: true } })
  }, validate)

  const quote = rules ? feeQuote(values.amount, rules.fee_percent, values.fee_payer) : null
  const feePayerLabel = rules?.fee_payers.find((o) => o.value === values.fee_payer)?.label
  const days = rules ? Array.from({ length: rules.dispatch_days_max - rules.dispatch_days_min + 1 }, (_, i) => rules.dispatch_days_min + i) : []

  return (
    <>
      <div className="sd-page-header">
        <div>
          <h1>New transaction</h1>
          <p>
            {isAgent
              ? 'Describe the deal you are arranging. You get one link for the buyer and one for the seller; nothing is binding until both accept.'
              : `Describe the deal and send the link to the ${otherSide}. Nothing is binding until they accept.`}
          </p>
        </div>
      </div>

      <FormAlert>{loadError}</FormAlert>
      {!rules && !loadError && <LoadingRegion label="Loading…"><div className="sd-card p-4"><SkeletonText lines={6} /></div></LoadingRegion>}

      {rules && (
        <form onSubmit={onSubmit} noValidate className="row g-3">
          <div className="col-lg-7">
            <section className="sd-card sd-panel">
              <h2 className="sd-panel-title">The deal</h2>
              <FormAlert>{form.formError}</FormAlert>
              <FormField label="What is being sold?" name="title" maxLength={120} required
                placeholder="e.g. iPhone 13, 128 GB, blue"
                value={values.title} onChange={form.handleChange} error={fieldErrors.title} />
              <TextAreaField label="Description" name="description" rows={4} maxLength={2000} required
                placeholder="Condition, model, what is included, anything you have agreed."
                help="Both sides see this. Be specific: it is what a dispute would be judged on."
                value={values.description} onChange={form.handleChange} error={fieldErrors.description} />
              <FormField label="Price (KES)" name="amount" type="number" inputMode="numeric" min={rules.min_amount}
                max={rules.max_amount} step="1" required
                help={`Whole shillings, between ${formatKES(rules.min_amount)} and ${formatKES(rules.max_amount)}.`}
                value={values.amount} onChange={form.handleChange} error={fieldErrors.amount} />
              <FeePayerChoice options={rules.fee_payers} value={values.fee_payer} onChange={form.handleChange}
                error={fieldErrors.fee_payer} />

              <div className="sd-field">
                <label htmlFor="dispatch_days" className="form-label">Seller dispatches within</label>
                <select id="dispatch_days" name="dispatch_days" className="form-select" value={values.dispatch_days}
                  onChange={form.handleChange} aria-describedby="dispatch-help">
                  {days.map((d) => <option key={d} value={d}>{d} {d === 1 ? 'day' : 'days'}</option>)}
                </select>
                <div id="dispatch-help" className="sd-field-help">
                  Counted from when the payment is secured. If the seller misses it, the buyer is refunded in full automatically.
                </div>
                {fieldErrors.dispatch_days && <div className="sd-field-error">{fieldErrors.dispatch_days}</div>}
              </div>

              <TextAreaField label="Delivery details" name="delivery_notes" rows={2} maxLength={500} optional
                placeholder="e.g. G4S to Nakuru, or collection in Westlands"
                value={values.delivery_notes} onChange={form.handleChange} error={fieldErrors.delivery_notes} />

              {quote && (
                <p className="d-lg-none small mb-2" aria-hidden="true">
                  Buyer pays <strong className="sd-figure">{formatKES(quote.buyerPays)}</strong> ·
                  Seller receives <strong className="sd-figure">{formatKES(quote.sellerReceives)}</strong>
                  {' '}(<a href="#price-summary">details</a>)
                </p>
              )}
              <SubmitButton loading={form.submitting} loadingText="Creating…" className="w-100 mt-2">
                {isAgent ? 'Create deal and get the two links' : 'Create deal and get the link'}
              </SubmitButton>
            </section>
          </div>

          <div className="col-lg-5">
            <aside id="price-summary" className="sd-card sd-panel sd-quote" aria-live="polite" aria-label="Price summary">
              <h2 className="sd-panel-title">Summary</h2>
              {quote ? (
                <FeeBreakdown amount={values.amount} fees={quote} feePercent={rules.fee_percent}
                  feePayerLabel={feePayerLabel} highlight={mySide} />
              ) : (
                <p className="text-secondary mb-0">Enter a price to see the fee and what each side pays.</p>
              )}
              <ul className="sd-field-help mt-3 mb-0 ps-3">
                <li>{isAgent ? 'The buyer and the seller have' : `The ${otherSide} has`} {rules.accept_hours} hours to accept.</li>
                <li>After acceptance, the buyer has {rules.pay_hours} hours to pay by M-Pesa.</li>
                <li>After delivery, the buyer has {rules.inspection_hours} hours to confirm or open a dispute; then the seller is paid.</li>
                <li>Terms can&apos;t be changed after acceptance. To change them, cancel and create a new deal.</li>
              </ul>
              {rules.payment_mode === 'simulated' && (
                <p className="sd-demo-note"><i className="bi bi-info-circle" aria-hidden="true" />
                  Test mode: M-Pesa is not connected yet, so payments are simulated and no real money moves.</p>
              )}
            </aside>
          </div>
        </form>
      )}
    </>
  )
}
