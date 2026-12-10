import { useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'

import { fetchDisputeOptions, openDispute } from '../../api/disputes.js'
import { parseApiError } from '../../api/errors.js'
import { fetchDeal } from '../../api/transactions.js'
import FormAlert from '../../components/forms/FormAlert.jsx'
import SubmitButton from '../../components/forms/SubmitButton.jsx'
import TextAreaField from '../../components/forms/TextAreaField.jsx'
import EmptyState from '../../components/ui/EmptyState.jsx'
import { LoadingRegion, SkeletonText } from '../../components/ui/Skeleton.jsx'
import StatusBadge from '../../components/ui/StatusBadge.jsx'
import { useToast } from '../../context/ToastContext.jsx'
import useForm from '../../hooks/useForm.js'
import usePageTitle from '../../hooks/usePageTitle.js'
import { formatKES } from '../../utils/format.js'
import '../../components/dashboard/dashboard.css'
import '../../components/transactions/transactions.css'
import './activity.css'

/**
 * Open a dispute on one deal: /disputes/new?deal=SD-XXXXXXXX (linked from
 * the deal page). The server decides whether a dispute is allowed; this page
 * only explains why not when it isn't.
 */
export default function OpenDisputePage() {
  usePageTitle('Open a dispute')
  const [params] = useSearchParams()
  const reference = params.get('deal') ?? ''
  const navigate = useNavigate()
  const toast = useToast()
  const [deal, setDeal] = useState(null)
  const [options, setOptions] = useState(null)
  const [loadError, setLoadError] = useState('')

  useEffect(() => {
    if (!reference) return
    Promise.all([fetchDeal(reference), fetchDisputeOptions()])
      .then(([d, o]) => { setDeal(d); setOptions(o) })
      .catch((err) => setLoadError(err?.response?.status === 404 ? 'not-found' : parseApiError(err).formError))
  }, [reference])

  const form = useForm({ reason: '', desired_outcome: '', description: '' })
  const { values, fieldErrors } = form

  const onSubmit = form.submit(async (data) => {
    const dispute = await openDispute({ ...data, reference })
    toast.success('Dispute opened. The payment is frozen until SafeDeal decides.')
    navigate(`/disputes/${dispute.reference}`, { replace: true })
  }, (v) => ({
    reason: v.reason ? '' : 'Choose what went wrong.',
    desired_outcome: v.desired_outcome ? '' : 'Choose the outcome you are asking for.',
    description: v.description.trim().length >= 20 ? '' : 'Describe what happened in a few sentences (at least 20 characters).',
  }))

  const back = <Link to={reference ? `/transactions/${reference}` : '/transactions'}><i className="bi bi-arrow-left me-1" aria-hidden="true" />Back to the transaction</Link>

  if (!reference || loadError === 'not-found') {
    return (
      <EmptyState icon="search" title="Choose a transaction first" className="sd-card"
        action={<Link to="/transactions" className="btn btn-outline-primary">Go to my transactions</Link>}>
        Disputes are opened from the page of the transaction that went wrong.
      </EmptyState>
    )
  }
  if (loadError) return <FormAlert>{loadError}</FormAlert>
  if (!deal || !options) {
    return (
      <LoadingRegion label="Loading…">
        <div className="sd-card p-4"><SkeletonText lines={6} /></div>
      </LoadingRegion>
    )
  }

  if (!deal.can_dispute) {
    return (
      <>
        <p className="mb-2">{back}</p>
        <EmptyState icon="info-circle" title="A dispute can't be opened on this deal" className="sd-card"
          action={deal.dispute
            ? <Link to={`/disputes/${deal.dispute.reference}`} className="btn btn-primary">View the dispute</Link>
            : <Link to={`/transactions/${reference}`} className="btn btn-outline-primary">Back to the transaction</Link>}>
          {deal.dispute
            ? 'A dispute is already open on this deal.'
            : ['pending_acceptance', 'awaiting_payment'].includes(deal.status)
              ? 'Disputes are for problems after the payment is secured. Until then, you can cancel the deal instead.'
              : 'This deal is closed, so a dispute can no longer be opened.'}
        </EmptyState>
      </>
    )
  }

  return (
    <>
      <p className="mb-2">{back}</p>
      <div className="sd-page-header">
        <div>
          <h1>Open a dispute</h1>
          <p>Tell us what went wrong. The payment stays frozen until SafeDeal decides.</p>
        </div>
      </div>

      <div className="row g-3">
        <div className="col-lg-7">
          <form className="sd-card sd-panel" onSubmit={onSubmit} noValidate>
            <FormAlert>{form.formError}</FormAlert>

            <fieldset className="sd-field" aria-describedby={fieldErrors.reason ? 'reason-error' : undefined}>
              <legend className="form-label">What went wrong?</legend>
              <div className="sd-reason-list">
                {options.reasons.map((r) => (
                  <label key={r.value} className={`sd-reason ${values.reason === r.value ? 'is-selected' : ''}`}>
                    <input type="radio" name="reason" value={r.value} className="form-check-input"
                      checked={values.reason === r.value} onChange={form.handleChange} />
                    {r.label}
                  </label>
                ))}
              </div>
              {fieldErrors.reason && <div id="reason-error" className="sd-field-error"><i className="bi bi-exclamation-circle" aria-hidden="true" /> {fieldErrors.reason}</div>}
            </fieldset>

            <div className="sd-field">
              <label htmlFor="desired_outcome" className="form-label">What are you asking for?</label>
              <select id="desired_outcome" name="desired_outcome" value={values.desired_outcome} onChange={form.handleChange}
                className={`form-select ${fieldErrors.desired_outcome ? 'is-invalid' : ''}`}
                aria-invalid={fieldErrors.desired_outcome ? true : undefined}
                aria-describedby={fieldErrors.desired_outcome ? 'outcome-error' : undefined}>
                <option value="">Choose…</option>
                {options.outcomes.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
              </select>
              {fieldErrors.desired_outcome && <div id="outcome-error" className="sd-field-error"><i className="bi bi-exclamation-circle" aria-hidden="true" /> {fieldErrors.desired_outcome}</div>}
            </div>

            <TextAreaField label="What happened?" name="description" rows={6} maxLength={3000}
              value={values.description} onChange={form.handleChange} error={fieldErrors.description}
              help="Dates, what was agreed, what you received, and anything you have already tried. Don't share passwords or PINs." />

            <SubmitButton loading={form.submitting} loadingText="Opening…">Open dispute</SubmitButton>
          </form>
        </div>

        <aside className="col-lg-5 d-flex flex-column gap-3">
          <section className="sd-card sd-panel" aria-labelledby="deal-title">
            <h2 id="deal-title" className="sd-panel-title">Transaction</h2>
            <p className="fw-semibold mb-1">{deal.title}</p>
            <p className="mb-2"><span className="sd-deal-ref">{deal.reference}</span> · {formatKES(deal.amount)}</p>
            <StatusBadge status={deal.status} />
          </section>
          <section className="sd-card sd-panel sd-next-step">
            <h2>Before you open it</h2>
            <p>Try talking to the {deal.my_side === 'buyer' ? 'seller' : 'buyer'} first: many problems are solved quickly.
              Once opened, a dispute can only be closed by a SafeDeal decision.</p>
          </section>
        </aside>
      </div>
    </>
  )
}
