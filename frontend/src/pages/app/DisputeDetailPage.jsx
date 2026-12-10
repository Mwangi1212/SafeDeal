import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import { fetchDispute, sendDisputeMessage } from '../../api/disputes.js'
import { parseApiError } from '../../api/errors.js'
import FormAlert from '../../components/forms/FormAlert.jsx'
import TextAreaField from '../../components/forms/TextAreaField.jsx'
import EmptyState from '../../components/ui/EmptyState.jsx'
import { LoadingRegion, Skeleton, SkeletonText } from '../../components/ui/Skeleton.jsx'
import StatusBadge from '../../components/ui/StatusBadge.jsx'
import { DISPUTE_STATUS } from '../../constants/disputeStatus.js'
import usePageTitle from '../../hooks/usePageTitle.js'
import { formatDateTime, formatKES } from '../../utils/format.js'
import '../../components/dashboard/dashboard.css'
import '../../components/transactions/transactions.css'
import './activity.css'

function nextStep(dispute) {
  if (dispute.status === 'open') {
    return 'A SafeDeal reviewer will pick this up soon. Meanwhile, add anything that helps: dates, what was agreed, courier details.'
  }
  if (dispute.status === 'under_review') {
    return 'A reviewer is looking at this dispute. They may ask questions here. Reply in this thread.'
  }
  return null
}

function Message({ message }) {
  const from = message.author_role === 'system' || message.author_role === 'staff' ? 'safedeal' : message.is_me ? 'me' : 'them'
  return (
    <li className={`sd-msg sd-msg--${from}`}>
      <div className="sd-msg__bubble">
        <p className="sd-msg__meta">
          {from === 'safedeal' && <i className="bi bi-shield-check me-1" aria-hidden="true" />}
          <strong>{message.author_label}</strong> · <time dateTime={message.created_at}>{formatDateTime(message.created_at)}</time>
        </p>
        <p className="sd-msg__body">{message.body}</p>
      </div>
    </li>
  )
}

function Reply({ reference, onSent }) {
  const [body, setBody] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const send = async (event) => {
    event.preventDefault()
    if (!body.trim()) {
      setError('Write a message first.')
      return
    }
    setBusy(true)
    setError('')
    try {
      onSent(await sendDisputeMessage(reference, body))
      setBody('')
    } catch (err) {
      setError(parseApiError(err).formError)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={send} className="sd-msg-reply" noValidate>
      <TextAreaField label="Add a message" name="body" rows={3} maxLength={2000} value={body}
        onChange={(e) => { setBody(e.target.value); setError('') }} error={error}
        help="Both sides and SafeDeal staff can read this thread." />
      <button type="submit" className="btn btn-primary" disabled={busy}>
        <i className="bi bi-send me-1" aria-hidden="true" />{busy ? 'Sending…' : 'Send'}
      </button>
    </form>
  )
}

export default function DisputeDetailPage() {
  const { reference } = useParams()
  const [dispute, setDispute] = useState(null)
  const [error, setError] = useState('')
  const [notFound, setNotFound] = useState(false)
  const threadEnd = useRef(null)
  usePageTitle(dispute ? `Dispute ${dispute.reference}` : 'Dispute')

  const load = useCallback(() => {
    fetchDispute(reference)
      .then(setDispute)
      .catch((err) => {
        if (err?.response?.status === 404) setNotFound(true)
        else setError(parseApiError(err).formError)
      })
  }, [reference])

  useEffect(load, [load])

  const onSent = (updated) => {
    setDispute(updated)
    requestAnimationFrame(() => threadEnd.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' }))
  }

  if (notFound) {
    return (
      <EmptyState icon="search" title="Dispute not found" className="sd-card"
        action={<Link to="/disputes" className="btn btn-outline-primary">Back to disputes</Link>}>
        This dispute doesn&apos;t exist, or you are not part of the deal.
      </EmptyState>
    )
  }
  if (error) return <FormAlert>{error}</FormAlert>
  if (!dispute) {
    return (
      <LoadingRegion label="Loading the dispute…">
        <Skeleton width="40%" height="1.8rem" className="mb-3" />
        <div className="sd-card p-4"><SkeletonText lines={6} /></div>
      </LoadingRegion>
    )
  }

  const step = nextStep(dispute)

  return (
    <>
      <p className="mb-2"><Link to="/disputes"><i className="bi bi-arrow-left me-1" aria-hidden="true" />Disputes</Link></p>
      <div className="sd-page-header">
        <div>
          <div className="sd-deal-head">
            <h1 className="mb-0">{dispute.reason_label}</h1>
            <StatusBadge status={dispute.status} statuses={DISPUTE_STATUS} />
          </div>
          <p>
            <span className="sd-deal-ref">{dispute.reference}</span> · Opened by {dispute.opened_by_me ? 'you' : `the ${dispute.opened_by_side}`} · {formatDateTime(dispute.created_at)}
          </p>
        </div>
      </div>

      <div className="row g-3">
        <div className="col-lg-7 d-flex flex-column gap-3">
          {step && (
            <section className="sd-card sd-panel sd-next-step">
              <h2>What happens next</h2>
              <p className="mb-0">{step}</p>
            </section>
          )}
          {!dispute.is_active && (
            <section className="sd-card sd-panel sd-next-step sd-next-step--done" aria-labelledby="decision-title">
              <h2 id="decision-title">SafeDeal&apos;s decision</h2>
              <p className="fw-semibold text-body">{dispute.status_label}</p>
              <p className="mb-0">{dispute.resolution_note}</p>
            </section>
          )}

          <section className="sd-card sd-panel" aria-labelledby="thread-title">
            <h2 id="thread-title" className="sd-panel-title">Messages</h2>
            <ol className="sd-msg-list">
              {dispute.messages.map((m) => <Message key={m.id} message={m} />)}
            </ol>
            <div ref={threadEnd} />
            {!dispute.is_active && <p className="sd-field-help mb-0 mt-3">This dispute is resolved, so the thread is closed.</p>}
            {dispute.is_active && dispute.my_side && <Reply reference={dispute.reference} onSent={onSent} />}
            {dispute.is_active && !dispute.my_side && (
              <p className="sd-field-help mb-0 mt-3">You arranged this deal as the agent, so you can follow the dispute but only the buyer and seller can write here.</p>
            )}
          </section>
        </div>

        <aside className="col-lg-5 d-flex flex-column gap-3">
          <section className="sd-card sd-panel" aria-labelledby="claim-title">
            <h2 id="claim-title" className="sd-panel-title">What was reported</h2>
            <dl className="sd-dispute-facts">
              <dt>Problem</dt><dd>{dispute.reason_label}</dd>
              <dt>Asking for</dt><dd>{dispute.desired_outcome_label}</dd>
              <dt>Details</dt><dd className="sd-description">{dispute.description}</dd>
            </dl>
          </section>
          <section className="sd-card sd-panel" aria-labelledby="deal-title">
            <h2 id="deal-title" className="sd-panel-title">Transaction</h2>
            <p className="fw-semibold mb-1">{dispute.deal.title}</p>
            <p className="mb-3"><span className="sd-deal-ref">{dispute.deal.reference}</span> · {formatKES(dispute.deal.amount)} · You are the {dispute.my_side ?? 'agent'}</p>
            <Link to={`/transactions/${dispute.deal.reference}`} className="btn btn-outline-primary btn-sm">View transaction</Link>
          </section>
        </aside>
      </div>
    </>
  )
}
