import { useEffect, useState } from 'react'
import { Link, Navigate, useLocation, useNavigate, useParams } from 'react-router-dom'

import { parseApiError } from '../api/errors.js'
import { acceptInvitation, declineInvitation, fetchInvitation, fetchInvitationPreview } from '../api/transactions.js'
import FormAlert from '../components/forms/FormAlert.jsx'
import { Deadline, FeeBreakdown } from '../components/transactions/DealParts.jsx'
import './invite.css'
import EmptyState from '../components/ui/EmptyState.jsx'
import { LoadingRegion, SkeletonText } from '../components/ui/Skeleton.jsx'
import { useAuth } from '../context/AuthContext.jsx'
import usePageTitle from '../hooks/usePageTitle.js'
import { formatKES } from '../utils/format.js'
import '../components/transactions/transactions.css'

/**
 * /deal/:token — the link a buyer or seller sends to the other side.
 *
 * Signed out (often a seller who got the link by email and has no account
 * yet): show who invited them, to what and for how much, then sign up or
 * sign in; both bring the person back here afterwards. Signed in: show the terms and, when the server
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
  const [preview, setPreview] = useState(null)

  useEffect(() => {
    if (status === 'authenticated' || status === 'loading') return
    fetchInvitationPreview(token).then(setPreview).catch(() => setPreview(false))
  }, [token, status])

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
    <section className="sd-invitepage">
      <div className="container sd-invite">{children}</div>
    </section>
  )

  if (status === 'loading') return shell(<LoadingRegion label="Loading…"><div className="sd-card p-4"><SkeletonText lines={4} /></div></LoadingRegion>)

  // Signed out: a warm welcome with the deal, then sign up or sign in (they come back here).
  if (status !== 'authenticated') {
    const p = preview || null
    const forSeller = p?.invited_side === 'seller'
    const role = p?.invited_side === 'seller' || p?.invited_side === 'buyer' ? p.invited_side : ''
    const action = p?.creator_side === 'agent' ? 'arranged a deal for you'
      : p?.creator_side === 'buyer' ? 'would like to buy from you' : 'would like to sell to you'
    const signUp = (
      <Link to={role ? `/register?role=${role}` : '/register'} state={{ from: pathname }} className="btn btn-primary btn-lg">
        Create a free account
      </Link>
    )
    const signIn = (
      <Link to="/login" state={{ from: pathname }} className={`btn btn-${p?.has_account ? 'primary' : 'outline-primary'} btn-lg`}>
        Sign in to view the deal
      </Link>
    )
    return shell(
      <div className="sd-welcome">
        <span className="sd-welcome__seal" aria-hidden="true"><i className="bi bi-shield-check" /></span>
        <p className="sd-welcome__eyebrow">You&apos;re invited</p>
        {p ? (
          <>
            <h1>{p.invitee_first_name ? `Hi ${p.invitee_first_name}, ` : ''}{p.inviter} {action}</h1>
            <div className="sd-welcome__deal">
              <span className="sd-welcome__deal-title">{p.title}</span>
              <span className="sd-welcome__deal-price sd-figure">{formatKES(p.amount)}</span>
            </div>
            {!p.is_open && <FormAlert type="warning">This invitation is no longer open.</FormAlert>}
          </>
        ) : (
          <h1>Someone would like to make a safe deal with you</h1>
        )}
        <p className="sd-welcome__lead">
          SafeDeal holds the payment until the item is delivered, so both of you are protected.
          {p?.has_account ? ' Sign in to see the full deal and reply.' : ' You don\'t need an account yet: create a free one to see the full deal and reply.'}
        </p>
        <ul className="sd-welcome__points">
          <li><i className="bi bi-lock" aria-hidden="true" /> The money is held by SafeDeal, not a stranger</li>
          <li><i className="bi bi-eye" aria-hidden="true" /> You see every detail before you agree</li>
          <li><i className="bi bi-hand-thumbs-up" aria-hidden="true" /> Free to join, and you can say no</li>
        </ul>
        <div className="sd-welcome__actions">
          {p?.has_account ? <>{signIn}{signUp}</> : <>{signUp}{signIn}</>}
        </div>
        <p className="sd-welcome__small">
          {forSeller && p.invitee_email
            ? <>Use <strong>{p.invitee_email}</strong>, the email this invitation was sent to{p.has_account ? '' : ', and choose “Seller”'}.</>
            : 'Use the email address the invitation was sent to.'}
        </p>
      </div>,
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
      <EmptyState icon="check2-circle" title="You declined this deal" className="sd-card"
        action={<Link to="/dashboard" className="btn btn-outline-primary">Go to your dashboard</Link>}>
        Thanks for letting them know. Nothing else is needed from you.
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
  const inviter = invite.created_by.name
  const initials = inviter.split(' ').map((p) => p[0]).slice(0, 2).join('').toUpperCase()
  const greeting = invite.invitee?.first_name ? `Hi ${invite.invitee.first_name},` : 'Hello,'
  const action = byAgent ? 'arranged a deal for you' : invite.creator_side === 'buyer' ? 'would like to buy from you' : 'would like to sell to you'

  return shell(
    <>
      <header className="sd-invite-head">
        <span className="sd-invite-head__avatar" aria-hidden="true">{initials}</span>
        <div>
          <p className="sd-invite-head__hi">{greeting}</p>
          <h1><strong>{inviter}</strong> {action} through SafeDeal</h1>
          <p className="sd-invite-head__sub">A protected deal: the payment is held safely until the item is delivered.</p>
        </div>
      </header>

      <FormAlert>{error}</FormAlert>
      {!open && <FormAlert type="warning">This invitation is no longer open.</FormAlert>}
      {open && invite.blocked_reason && <FormAlert type="warning">{invite.blocked_reason}</FormAlert>}

      <div className="row g-3">
        <div className="col-md-7">
          <section className="sd-card sd-panel sd-invite-deal h-100" aria-labelledby="inv-terms">
            <p className="sd-invite-deal__ref">Deal {invite.reference}</p>
            <h2 id="inv-terms" className="sd-invite-deal__title">{invite.title}</h2>
            <p className="sd-description">{invite.description}</p>
            <dl className="sd-invite-facts mt-3">
              <div><dt>{me === 'seller' ? 'Send it within' : 'Seller sends it within'}</dt><dd>{invite.dispatch_days} {invite.dispatch_days === 1 ? 'day' : 'days'} of payment</dd></div>
              {invite.delivery_notes && <div><dt>Delivery</dt><dd>{invite.delivery_notes}</dd></div>}
              {byAgent && invite.other_party && <div><dt>The {other}</dt><dd>{invite.other_party.name} (accepted)</dd></div>}
            </dl>
          </section>
        </div>
        <div className="col-md-5">
          <section className="sd-card sd-panel h-100" aria-labelledby="inv-price">
            <h2 id="inv-price" className="sd-panel-title">Price</h2>
            <FeeBreakdown amount={invite.amount} fees={invite.fees} feePercent={invite.fee_percent} highlight={me} />
          </section>
        </div>
      </div>

      {open && (
        <section className="sd-card sd-panel sd-invite-means mt-3" aria-labelledby="means-title">
          <h2 id="means-title" className="sd-panel-title">What accepting means</h2>
          <ol>
            <li>You agree to the deal as described above.</li>
            {me === 'seller' ? (
              <>
                <li>The buyer pays SafeDeal by M-Pesa. We tell you when the money is secured.</li>
                <li>Then you send the item and record how you sent it.</li>
                <li>When the buyer confirms delivery, the money goes to your SafeDeal wallet.</li>
              </>
            ) : (
              <>
                <li>You pay SafeDeal by M-Pesa. The seller doesn&apos;t get it yet.</li>
                <li>The seller sends the item. You have time to check it.</li>
                <li>When you confirm, the seller is paid. If something&apos;s wrong, you can open a dispute.</li>
              </>
            )}
          </ol>
          <Deadline label="Please reply by" at={invite.accept_by} />

          {invite.can_respond && !declining && (
            <div className="sd-invite__actions">
              <button type="button" className="btn btn-primary btn-lg" onClick={accept} disabled={!!busy}>
                {busy === 'accept' ? 'Accepting…' : 'Accept the deal'}
              </button>
              <button type="button" className="btn btn-outline-secondary btn-lg" onClick={() => setDeclining(true)} disabled={!!busy}>
                No thanks
              </button>
            </div>
          )}
          {declining && (
            <div className="sd-invite-decline" role="group" aria-labelledby="decline-title">
              <h3 id="decline-title" className="h6">Decline this deal?</h3>
              <label htmlFor="decline-reason" className="form-label small">A short reason for {inviter.split(' ')[0]} <span className="sd-field-optional">(optional)</span></label>
              <input id="decline-reason" className="form-control mb-2" maxLength={300} value={reason} onChange={(e) => setReason(e.target.value)} />
              <div className="d-flex gap-2">
                <button type="button" className="btn btn-danger" onClick={decline} disabled={!!busy}>
                  {busy === 'decline' ? 'Declining…' : 'Decline'}
                </button>
                <button type="button" className="btn btn-link" onClick={() => setDeclining(false)} disabled={!!busy}>Go back</button>
              </div>
            </div>
          )}
        </section>
      )}
    </>,
  )
}
