import { useCallback, useEffect, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'

import { parseApiError } from '../../api/errors.js'
import { cancelDeal, fetchDeal } from '../../api/transactions.js'
import FormAlert from '../../components/forms/FormAlert.jsx'
import { Deadline, FeeBreakdown, Party } from '../../components/transactions/DealParts.jsx'
import EmptyState from '../../components/ui/EmptyState.jsx'
import { LoadingRegion, Skeleton, SkeletonText } from '../../components/ui/Skeleton.jsx'
import StatusBadge from '../../components/ui/StatusBadge.jsx'
import { useToast } from '../../context/ToastContext.jsx'
import usePageTitle from '../../hooks/usePageTitle.js'
import { formatDateTime } from '../../utils/format.js'
import '../../components/transactions/transactions.css'

/** What happens next, from the point of view of the person looking. */
function nextStep(deal) {
  const other = deal.my_side === 'buyer' ? 'seller' : 'buyer'
  switch (deal.status) {
    case 'pending_acceptance':
      return {
        title: `Waiting for the ${other} to accept`,
        text: `Send them the link below. They need a SafeDeal account to accept.`,
        deadline: ['Invitation expires', deal.accept_by],
      }
    case 'awaiting_payment':
      return deal.my_side === 'buyer'
        ? {
          title: 'Next: pay into SafeDeal',
          text: 'Payment by M-Pesa is coming in the next update. Your money will be held safely until you confirm you received the item.',
          deadline: ['Pay by', deal.pay_by],
        }
        : {
          title: 'Waiting for the buyer to pay',
          text: "Don't send the item yet. You'll be told when the payment is secured.",
          deadline: ['Buyer pays by', deal.pay_by],
        }
    case 'cancelled':
      return { title: 'This deal is closed', text: deal.close_reason || 'It was cancelled.' }
    default:
      return null
  }
}

function CancelPanel({ deal, onCancelled }) {
  const [open, setOpen] = useState(false)
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const toast = useToast()

  const confirm = async () => {
    setBusy(true)
    setError('')
    try {
      onCancelled(await cancelDeal(deal.reference, reason))
      toast.success('The deal was cancelled.')
    } catch (err) {
      setError(parseApiError(err).formError)
    } finally {
      setBusy(false)
    }
  }

  if (!open) {
    return (
      <button type="button" className="btn btn-outline-danger btn-sm" onClick={() => setOpen(true)}>
        <i className="bi bi-x-circle me-1" aria-hidden="true" /> Cancel this deal
      </button>
    )
  }
  return (
    <div className="sd-card p-3 mt-2" role="group" aria-labelledby="cancel-title">
      <h3 id="cancel-title" className="h6">Cancel this deal?</h3>
      <p className="small text-secondary mb-2">The other side will see that you cancelled, and your reason. This can&apos;t be undone.</p>
      <FormAlert>{error}</FormAlert>
      <label htmlFor="cancel-reason" className="form-label small">Reason <span className="sd-field-optional">(optional)</span></label>
      <input id="cancel-reason" className="form-control mb-2" maxLength={300} value={reason}
        onChange={(e) => setReason(e.target.value)} placeholder="e.g. Item no longer available" />
      <div className="d-flex gap-2">
        <button type="button" className="btn btn-danger btn-sm" onClick={confirm} disabled={busy}>
          {busy ? 'Cancelling…' : 'Yes, cancel the deal'}
        </button>
        <button type="button" className="btn btn-link btn-sm" onClick={() => setOpen(false)} disabled={busy}>Keep the deal</button>
      </div>
    </div>
  )
}

function InviteLink({ url }) {
  const toast = useToast()
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(url)
      toast.success('Link copied. Paste it into WhatsApp, SMS or email.')
    } catch {
      toast.error('Could not copy. Select the link and copy it by hand.')
    }
  }
  const message = encodeURIComponent(`I've created a protected SafeDeal transaction for us. Open this link to see the terms and accept: ${url}`)
  return (
    <>
      <label htmlFor="invite-url" className="form-label small fw-semibold">Invitation link</label>
      <div className="sd-invite-link">
        <input id="invite-url" className="form-control" value={url} readOnly onFocus={(e) => e.target.select()} />
        <button type="button" className="btn btn-primary" onClick={copy}>
          <i className="bi bi-clipboard me-1" aria-hidden="true" /> Copy
        </button>
        <a className="btn btn-outline-primary" href={`https://wa.me/?text=${message}`} target="_blank" rel="noopener noreferrer">
          <i className="bi bi-whatsapp me-1" aria-hidden="true" /> WhatsApp
        </a>
      </div>
      <p className="sd-field-help mb-0">Anyone with this link can see the terms, so only send it to the person you are dealing with.</p>
    </>
  )
}

export default function TransactionDetailPage() {
  const { reference } = useParams()
  const location = useLocation()
  const [deal, setDeal] = useState(null)
  const [error, setError] = useState('')
  const [notFound, setNotFound] = useState(false)
  usePageTitle(deal ? deal.title : 'Transaction')

  const load = useCallback(() => {
    fetchDeal(reference)
      .then(setDeal)
      .catch((err) => {
        if (err?.response?.status === 404) setNotFound(true)
        else setError(parseApiError(err).formError)
      })
  }, [reference])

  useEffect(load, [load])

  if (notFound) {
    return (
      <EmptyState icon="search" title="Transaction not found" className="sd-card"
        action={<Link to="/transactions" className="btn btn-outline-primary">Back to my transactions</Link>}>
        This deal doesn&apos;t exist, or you are not part of it.
      </EmptyState>
    )
  }
  if (error) return <FormAlert>{error}</FormAlert>
  if (!deal) {
    return (
      <LoadingRegion label="Loading the transaction…">
        <Skeleton width="40%" height="1.8rem" className="mb-3" />
        <div className="sd-card p-4"><SkeletonText lines={6} /></div>
      </LoadingRegion>
    )
  }

  const step = nextStep(deal)
  const otherSide = deal.my_side === 'buyer' ? 'seller' : 'buyer'

  return (
    <>
      <p className="mb-2"><Link to="/transactions"><i className="bi bi-arrow-left me-1" aria-hidden="true" />My transactions</Link></p>
      {location.state?.created && deal.status === 'pending_acceptance' && (
        <FormAlert type="success">Deal created. Now send the invitation link to the {otherSide}.</FormAlert>
      )}

      <div className="sd-page-header">
        <div>
          <div className="sd-deal-head">
            <h1 className="mb-0">{deal.title}</h1>
            <StatusBadge status={deal.status} />
          </div>
          <p><span className="sd-deal-ref">{deal.reference}</span> · You are the {deal.my_side} · Created {formatDateTime(deal.created_at)}</p>
        </div>
      </div>

      <div className="row g-3">
        <div className="col-lg-7 d-flex flex-column gap-3">
          {step && (
            <section className="sd-card sd-panel sd-next-step" aria-labelledby="next-title">
              <h2 id="next-title">{step.title}</h2>
              <p>{step.text}</p>
              {step.deadline && <Deadline label={step.deadline[0]} at={step.deadline[1]} />}
              {deal.invite_url && <div className="mt-3"><InviteLink url={deal.invite_url} /></div>}
            </section>
          )}

          <section className="sd-card sd-panel" aria-labelledby="terms-title">
            <h2 id="terms-title" className="sd-panel-title">Agreed terms</h2>
            <p className="sd-description mb-3">{deal.description}</p>
            <dl className="row small mb-0">
              <dt className="col-sm-5 text-secondary fw-normal">Seller dispatches within</dt>
              <dd className="col-sm-7">{deal.dispatch_days} {deal.dispatch_days === 1 ? 'day' : 'days'} of the payment being secured</dd>
              {deal.delivery_notes && (<>
                <dt className="col-sm-5 text-secondary fw-normal">Delivery</dt>
                <dd className="col-sm-7">{deal.delivery_notes}</dd>
              </>)}
            </dl>
          </section>

          <section className="sd-card sd-panel" aria-labelledby="timeline-title">
            <h2 id="timeline-title" className="sd-panel-title">Timeline</h2>
            <ol className="sd-timeline">
              {deal.timeline.map((event, i) => (
                <li key={i}>
                  <div className="sd-timeline__label">{event.label}</div>
                  <div className="sd-timeline__meta">{event.by} · {formatDateTime(event.created_at)}</div>
                  {event.note && <p className="sd-timeline__note">{event.note}</p>}
                </li>
              ))}
            </ol>
          </section>
        </div>

        <div className="col-lg-5 d-flex flex-column gap-3">
          <section className="sd-card sd-panel" aria-labelledby="money-title">
            <h2 id="money-title" className="sd-panel-title">Price</h2>
            <FeeBreakdown amount={deal.amount} fees={deal.fees} feePercent={deal.fee_percent}
              feePayerLabel={deal.fee_payer_label} highlight={deal.my_side} />
            <p className="sd-demo-note"><i className="bi bi-info-circle" aria-hidden="true" />
              Development mode: no real money moves and no fee is charged.</p>
          </section>

          <section className="sd-card sd-panel" aria-labelledby="people-title">
            <h2 id="people-title" className="sd-panel-title">People</h2>
            <Party role="Buyer" person={deal.buyer} isMe={deal.my_side === 'buyer'} />
            <Party role="Seller" person={deal.seller} isMe={deal.my_side === 'seller'} />
          </section>

          {deal.can_cancel && <div><CancelPanel deal={deal} onCancelled={setDeal} /></div>}
        </div>
      </div>
    </>
  )
}
