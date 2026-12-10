import { useEffect, useState } from 'react'
import { Link, Navigate, useLocation, useNavigate, useParams } from 'react-router-dom'

import { parseApiError } from '../api/errors.js'
import { acceptInvitation, declineInvitation, fetchInvitation } from '../api/transactions.js'
import FormAlert from '../components/forms/FormAlert.jsx'
import { Deadline, FeeBreakdown } from '../components/transactions/DealParts.jsx'
import EmptyState from '../components/ui/EmptyState.jsx'
import { LoadingRegion, SkeletonText } from '../components/ui/Skeleton.jsx'
import { useAuth } from '../context/AuthContext.jsx'
import usePageTitle from '../hooks/usePageTitle.js'
import { formatKES } from '../utils/format.js'
import '../components/transactions/transactions.css'

/**
 * /deal/:token — the link a buyer or seller sends to the other side.
 *
 * Signed out: explain what it is and offer log in / sign up; both bring the
 * person back here afterwards. Signed in: show the terms and, when the server
 * says they may, Accept / Decline. Every rule (role, expiry, one use) is
 * decided by the server; this page only explains its answer.
 *
 * An agent's deal has two links, one for the buyer and one for the seller;
 * the server tells this page which side the opened link is for.
 */
export default function InvitePage() {
  usePageTitle('Deal invitation')
  const { token } = useParams()
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const { status, refreshSession } = useAuth()
  const [invite, setInvite] = useState(null)
  const [error, setError] = useState('')
  const [notFound, setNotFound] = useState(false)
  const [busy, setBusy] = useState('')
  const [declining, setDeclining] = useState(false)
  const [reason, setReason] = useState('')
  const [declined, setDeclined] = useState('')

  useEffect(() => {
    if (status !== 'authenticated') return
    fetchInvitation(token)
      .then(setInvite)
      .catch((err) => {
        if (err?.response?.status === 404) setNotFound(true)
        else setError(parseApiError(err).formError)
      })
  }, [token, status])

  const accept = async () => {
    setBusy('accept')
    setError('')
    try {
      const deal = await acceptInvitation(token)
      refreshSession?.()
      navigate(`/transactions/${deal.reference}`, { replace: true })
    } catch (err) {
      setError(parseApiError(err).formError)
      setBusy('')
    }
  }

  const decline = async () => {
    setBusy('decline')
    setError('')
    try {
      const res = await declineInvitation(token, reason)
      setDeclined(res.detail)
    } catch (err) {
      setError(parseApiError(err).formError)
    } finally {
      setBusy('')
    }
  }

  const shell = (children) => (
    <section className="sd-section">
      <div className="container sd-invite">{children}</div>
    </section>
  )

  if (status === 'loading') return shell(<LoadingRegion label="Loading…"><div className="sd-card p-4"><SkeletonText lines={4} /></div></LoadingRegion>)

  if (status !== 'authenticated') {
    return shell(
      <section className="sd-card sd-panel text-center">
        <span className="sd-icon-tile mb-3"><i className="bi bi-shield-lock" aria-hidden="true" /></span>
        <h1 className="h3">You&apos;ve been invited to a protected deal</h1>
        <p className="text-secondary">
          Someone wants to buy or sell with you through SafeDeal. Log in or create a free account to see the
          terms. You&apos;ll come straight back to this deal.
        </p>
        <div className="sd-invite__actions justify-content-center">
          <Link to="/login" state={{ from: pathname }} className="btn btn-primary">Log in</Link>
          <Link to="/register" state={{ from: pathname }} className="btn btn-outline-primary">Create an account</Link>
        </div>
        <p className="small text-secondary mt-3 mb-0">
          SafeDeal holds the payment until the buyer confirms they received the item.{' '}
          <Link to="/how-it-works">How it works</Link>
        </p>
      </section>,
    )
  }

  if (notFound) {
    return shell(
      <EmptyState icon="link-45deg" title="This link doesn't work" className="sd-card"
        action={<Link to="/dashboard" className="btn btn-outline-primary">Go to your dashboard</Link>}>
        Check that you copied the whole link, or ask the other person to send it again.
      </EmptyState>,
    )
  }
  if (invite?.already_joined) return <Navigate to={`/transactions/${invite.reference}`} replace />
  if (declined) {
    return shell(
      <EmptyState icon="x-circle" title="Deal declined" className="sd-card"
        action={<Link to="/dashboard" className="btn btn-outline-primary">Go to your dashboard</Link>}>
        {declined}
      </EmptyState>,
    )
  }
  if (!invite) {
    return shell(error ? <FormAlert>{error}</FormAlert> : (
      <LoadingRegion label="Loading the invitation…"><div className="sd-card p-4"><SkeletonText lines={6} /></div></LoadingRegion>
    ))
  }

  const me = invite.invited_side
  const other = me === 'buyer' ? 'seller' : 'buyer'
  const byAgent = invite.creator_side === 'agent'
  const open = invite.status === 'pending_acceptance'

  return shell(
    <>
      <p className="sd-eyebrow mb-1">Deal invitation · <span className="sd-deal-ref">{invite.reference}</span></p>
      <h1 className="h2">{invite.title}</h1>
      <p className="text-secondary">
        {byAgent ? (
          <>
            {invite.created_by.name}, an agent, has arranged a deal with you as the <strong>{me}</strong> for{' '}
            <strong>{formatKES(invite.amount)}</strong>.
            {invite.other_party
              ? <> The {other}, {invite.other_party.name}, has already accepted.</>
              : <> The {other} gets their own link.</>}
          </>
        ) : (
          <>
            {invite.created_by.name} wants to {invite.creator_side === 'seller' ? 'sell to' : 'buy from'} you
            for <strong>{formatKES(invite.amount)}</strong>.
          </>
        )}
      </p>

      <FormAlert>{error}</FormAlert>
      {!open && <FormAlert type="warning">This invitation is no longer open ({invite.status_label.toLowerCase()}).</FormAlert>}
      {open && invite.blocked_reason && <FormAlert type="warning">{invite.blocked_reason}</FormAlert>}

      <div className="row g-3">
        <div className="col-md-7">
          <section className="sd-card sd-panel h-100" aria-labelledby="inv-terms">
            <h2 id="inv-terms" className="sd-panel-title">Terms</h2>
            <p className="sd-description mb-3">{invite.description}</p>
            <dl className="row small mb-0">
              <dt className="col-sm-6 text-secondary fw-normal">Seller dispatches within</dt>
              <dd className="col-sm-6">{invite.dispatch_days} {invite.dispatch_days === 1 ? 'day' : 'days'} of payment</dd>
              {invite.delivery_notes && (<>
                <dt className="col-sm-6 text-secondary fw-normal">Delivery</dt>
                <dd className="col-sm-6">{invite.delivery_notes}</dd>
              </>)}
            </dl>
          </section>
        </div>
        <div className="col-md-5">
          <section className="sd-card sd-panel h-100" aria-labelledby="inv-price">
            <h2 id="inv-price" className="sd-panel-title">Price</h2>
            <FeeBreakdown amount={invite.amount} fees={invite.fees} feePercent={invite.fee_percent}
              feePayerLabel={invite.fee_payer_label} highlight={me} />
            <p className="sd-demo-note"><i className="bi bi-shield-lock" aria-hidden="true" />
              The buyer pays SafeDeal by M-Pesa. The seller is paid only after the buyer confirms delivery.</p>
          </section>
        </div>
      </div>

      {open && <div className="mt-3"><Deadline label="Accept by" at={invite.accept_by} /></div>}

      {open && invite.can_respond && !declining && (
        <div className="sd-invite__actions">
          <button type="button" className="btn btn-primary btn-lg" onClick={accept} disabled={!!busy}>
            {busy === 'accept' ? 'Accepting…' : `Accept as the ${me}`}
          </button>
          <button type="button" className="btn btn-outline-secondary btn-lg" onClick={() => setDeclining(true)} disabled={!!busy}>
            Decline
          </button>
        </div>
      )}
      {open && invite.can_respond && (
        <p className="small text-secondary mt-2 mb-0">
          By accepting you agree to these terms. They can&apos;t be changed afterwards.
          {me === 'buyer' && ' You will then have time to pay into SafeDeal by M-Pesa.'}
        </p>
      )}

      {declining && (
        <div className="sd-card p-3 mt-3" role="group" aria-labelledby="decline-title">
          <h2 id="decline-title" className="h6">Decline this deal?</h2>
          <label htmlFor="decline-reason" className="form-label small">Reason <span className="sd-field-optional">(optional, shown to the {byAgent ? 'agent' : other})</span></label>
          <input id="decline-reason" className="form-control mb-2" maxLength={300} value={reason} onChange={(e) => setReason(e.target.value)} />
          <div className="d-flex gap-2">
            <button type="button" className="btn btn-danger" onClick={decline} disabled={!!busy}>
              {busy === 'decline' ? 'Declining…' : 'Decline the deal'}
            </button>
            <button type="button" className="btn btn-link" onClick={() => setDeclining(false)} disabled={!!busy}>Go back</button>
          </div>
        </div>
      )}
    </>,
  )
}
