import { useCallback, useEffect, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'

import { parseApiError } from '../../api/errors.js'
import { acceptInvitation, cancelDeal, declineInvitation, fetchDeal } from '../../api/transactions.js'
import FormAlert from '../../components/forms/FormAlert.jsx'
import { ConfirmAction, DispatchPanel, PayPanel, actions } from '../../components/transactions/DealActions.jsx'
import ShareLinks from '../../components/transactions/ShareLinks.jsx'
import { Deadline, FeeBreakdown, Party } from '../../components/transactions/DealParts.jsx'
import EmptyState from '../../components/ui/EmptyState.jsx'
import { LoadingRegion, Skeleton, SkeletonText } from '../../components/ui/Skeleton.jsx'
import StatusBadge from '../../components/ui/StatusBadge.jsx'
import usePageTitle from '../../hooks/usePageTitle.js'
import { formatDateTime, formatKES } from '../../utils/format.js'
import '../../components/transactions/transactions.css'

/** What happens next, from the point of view of the person looking. */
function nextStep(deal) {
  const role = deal.my_role
  const buyer = role === 'buyer'
  const seller = role === 'seller'
  switch (deal.status) {
    case 'pending_acceptance': {
      if (deal.respond_token) {
        return {
          title: `${deal.buyer?.name ?? 'A buyer'} sent you this deal`,
          text: 'They started it from your SafeDeal link. Check the terms and the price below, then accept or decline.',
          deadline: ['Answer by', deal.accept_by],
        }
      }
      if (deal.seller_invitation) {
        const inv = deal.seller_invitation
        return {
          title: `Invitation sent to ${inv.name}`,
          text: `We emailed ${inv.email} a secure link to review and accept. You'll be notified when they answer.`,
          deadline: ['Invitation expires', deal.accept_by],
        }
      }
      if (!deal.invite_links.length && role === 'buyer' && !deal.seller) {
        return {
          title: 'Sent to the seller',
          text: "The seller has been notified and will review your terms. You'll get a notification when they accept.",
          deadline: ['Seller answers by', deal.accept_by],
        }
      }
      const waitingFor = deal.invite_links.map((l) => l.side)
      const who = waitingFor.length > 1 ? 'the buyer and the seller' : `the ${waitingFor[0] ?? 'other side'}`
      return {
        title: role === 'agent' || deal.invite_links.length ? `Waiting for ${who} to accept` : 'Waiting for the other side to accept',
        text: deal.invite_links.length
          ? `Send ${waitingFor.length > 1 ? 'each of them their own link' : 'them the link'} below. They need a free SafeDeal account to accept.`
          : 'The deal starts once everyone has accepted.',
        deadline: ['Invitation expires', deal.accept_by],
      }
    }
    case 'awaiting_payment':
      return buyer
        ? { title: 'Next: pay into SafeDeal by M-Pesa', text: 'Your money is held by SafeDeal, not the seller, until you confirm you received the item.', deadline: ['Pay by', deal.pay_by] }
        : { title: 'Waiting for the buyer to pay', text: "Don't send the item yet. You'll be told as soon as the payment is secured.", deadline: ['Buyer pays by', deal.pay_by] }
    case 'awaiting_dispatch':
      return seller
        ? { title: 'Payment secured: send the item', text: 'The buyer\'s money is held by SafeDeal. Send the item, then record how you sent it.', deadline: ['Dispatch by', deal.dispatch_by] }
        : { title: 'Payment secured. Waiting for the seller to dispatch', text: 'If the seller does not dispatch in time, the buyer is refunded automatically.', deadline: ['Seller dispatches by', deal.dispatch_by] }
    case 'shipped':
      return buyer
        ? { title: 'Your item is on its way', text: 'When it arrives, check it. If everything is as agreed, confirm to release the payment.' }
        : { title: 'Item dispatched', text: seller ? 'When the buyer has it, mark it as delivered. The buyer then has time to inspect it.' : 'Waiting for delivery.' }
    case 'awaiting_confirmation':
      return buyer
        ? { title: 'Check the item, then confirm', text: 'If it is as agreed, confirm to pay the seller. If not, open a dispute before the time runs out: after that the seller is paid automatically.', deadline: ['Confirm or dispute by', deal.confirm_by] }
        : { title: 'Waiting for the buyer to confirm', text: 'The buyer is inspecting the item. If they do nothing, the payment is released when the time runs out.', deadline: ['Payment released by', deal.confirm_by] }
    case 'release_pending':
      return { title: 'Payment release in progress', text: "The protected money is on its way to the seller's SafeDeal wallet. The deal completes when the release is confirmed." }
    case 'completed':
      return {
        title: 'Deal completed',
        text: seller
          ? <>The payment was added to your <Link to="/wallet">SafeDeal wallet</Link>. You can withdraw it to M-Pesa.</>
          : "The payment was released to the seller's SafeDeal wallet.",
        done: true,
      }
    case 'refund_pending':
      return { title: 'Refund in progress', text: "The protected money is on its way back to the buyer's SafeDeal wallet." }
    case 'refunded':
      return {
        title: 'Buyer refunded',
        text: buyer
          ? <>Everything you paid was returned to your <Link to="/wallet">SafeDeal wallet</Link>. You can withdraw it to M-Pesa.</>
          : "The buyer's money was returned to their SafeDeal wallet.",
        done: true,
      }
    case 'cancelled':
      return { title: 'This deal is closed', text: deal.close_reason || 'It was cancelled.' }
    case 'disputed':
      return { title: 'This deal is in dispute', text: 'The payment is frozen until SafeDeal decides. Follow the dispute and add information there.' }
    default:
      return null
  }
}

/** The nine stages of a deal, from creation to the money being released. */
function stagesOf(deal) {
  const st = deal.status
  const paidStages = ['payment_secured', 'awaiting_dispatch', 'shipped', 'delivered', 'awaiting_confirmation',
    'release_pending', 'completed', 'disputed', 'refund_pending', 'refunded']
  const confirmed = ['release_pending', 'completed'].includes(st)
  const invitee = { buyer: 'Seller', seller: 'Buyer', agent: 'Buyer and seller' }[deal.creator_side] ?? 'Seller'
  return [
    { label: 'Deal created', done: true },
    { label: `${invitee} invited`, done: true },
    { label: `${invitee} accepted`, done: Boolean(deal.accepted_at) },
    { label: 'Payment pending', done: Boolean(deal.paid_at) || paidStages.includes(st) },
    { label: 'Payment confirmed', done: Boolean(deal.paid_at) },
    { label: 'Dispatched', done: Boolean(deal.shipment?.dispatched_at) },
    { label: 'Delivered', done: Boolean(deal.shipment?.delivered_at) },
    { label: 'Buyer confirmed', done: confirmed },
    { label: 'Completed', done: st === 'completed' },
  ]
}

const STOPPED = {
  cancelled: 'This deal was cancelled.',
  disputed: 'Paused: a dispute is open.',
  refund_pending: 'Stopped: the buyer is being refunded.',
  refunded: 'Stopped: the buyer was refunded.',
}

function DealProgress({ deal }) {
  const stages = stagesOf(deal)
  const current = stages.findIndex((s) => !s.done)
  const stopped = STOPPED[deal.status]
  return (
    <section className="sd-card sd-panel sd-progress" aria-label="Deal progress">
      <ol className="sd-progress__list">
        {stages.map((stage, i) => {
          const state = stage.done ? 'done' : i === current && !stopped ? 'current' : 'todo'
          return (
            <li key={stage.label} className={`is-${state}`} aria-current={state === 'current' ? 'step' : undefined}>
              <span className="sd-progress__dot">{stage.done ? <i className="bi bi-check-lg" aria-hidden="true" /> : i + 1}</span>
              <span className="sd-progress__label">{stage.label}</span>
            </li>
          )
        })}
      </ol>
      {stopped && <p className="sd-progress__stopped">{stopped}</p>}
    </section>
  )
}

const INVITE_STATUS = {
  pending: { label: 'Waiting for reply', tone: 'amber' },
  accepted: { label: 'Accepted', tone: 'green' },
  declined: { label: 'Declined', tone: 'red' },
  expired: { label: 'Expired', tone: 'neutral' },
  cancelled: { label: 'Cancelled', tone: 'neutral' },
}

/** For the buyer: who they invited and how the invitation stands. */
function InvitationPanel({ invitation }) {
  const look = INVITE_STATUS[invitation.status] ?? INVITE_STATUS.pending
  return (
    <section className="sd-card sd-panel" aria-labelledby="invite-title">
      <div className="d-flex justify-content-between align-items-center gap-2 mb-2">
        <h2 id="invite-title" className="sd-panel-title mb-0">Seller invitation</h2>
        <span className={`sd-pill is-${look.tone}`}>{look.label}</span>
      </div>
      <dl className="sd-invite-facts">
        <div><dt>Name</dt><dd>{invitation.name}</dd></div>
        <div><dt>Email</dt><dd>{invitation.email}</dd></div>
        {invitation.phone && <div><dt>Phone</dt><dd>{invitation.phone}</dd></div>}
        <div><dt>Emailed</dt><dd>{invitation.emailed_at ? formatDateTime(invitation.emailed_at) : 'Sending…'}</dd></div>
      </dl>
    </section>
  )
}

/** The action panel for the person looking, under the "next step" text. */
function RespondPanel({ deal, onUpdated, reload }) {
  return (
    <div className="d-flex flex-wrap gap-2 align-items-start">
      <ConfirmAction label="Accept the deal" icon="check2-circle" variant="success"
        confirmTitle="Accept these terms?" confirmLabel="Yes, accept"
        confirmText="The buyer then has time to pay by M-Pesa. Don't send the item until the payment is secured."
        run={() => acceptInvitation(deal.respond_token)} onDone={onUpdated} success="Deal accepted. The buyer has been told to pay." />
      <ConfirmAction label="Decline" icon="x-circle" variant="outline-secondary" withReason
        reasonLabel="Reason for the buyer"
        confirmTitle="Decline this deal?" confirmLabel="Decline the deal"
        confirmText="The deal closes and the buyer sees that you declined."
        run={(reason) => declineInvitation(deal.respond_token, reason)} onDone={() => reload()} success="Deal declined." />
    </div>
  )
}

function StepActions({ deal, onUpdated, reload }) {
  if (deal.respond_token) return <RespondPanel deal={deal} onUpdated={onUpdated} reload={reload} />
  if (deal.status === 'awaiting_payment' && deal.payment?.can_pay) {
    return <PayPanel deal={deal} onUpdated={(d) => (d ? onUpdated(d) : reload())} />
  }
  if (deal.can_dispatch) {
    return (
      <>
        <DispatchPanel deal={deal} onUpdated={onUpdated} />
        {deal.can_refund && (
          <div className="mt-3 pt-3 border-top">
            <p className="small text-secondary mb-2">Can&apos;t deliver after all?</p>
            <ConfirmAction label="Cancel and refund the buyer" icon="arrow-counterclockwise" variant="outline-danger"
              confirmTitle="Refund the buyer?" confirmLabel="Yes, refund the buyer" withReason
              confirmText={`The buyer gets back ${formatKES(deal.fees.buyer_pays)} in their SafeDeal wallet and the deal closes. This can't be undone.`}
              run={actions.refund(deal)} onDone={onUpdated} success="Refund started." />
          </div>
        )}
      </>
    )
  }
  const buttons = []
  if (deal.can_confirm) {
    buttons.push(
      <ConfirmAction key="confirm" label="Confirm and release payment" icon="check2-circle" variant="success"
        confirmTitle="Release the payment to the seller?" confirmLabel="Yes, the item is as agreed"
        confirmText={`The seller receives ${formatKES(deal.fees.seller_receives)} in their SafeDeal wallet and the deal is completed. You can't open a dispute afterwards.`}
        run={actions.confirm(deal)} onDone={onUpdated} success="Payment released. Thank you for using SafeDeal." />,
    )
  }
  if (deal.can_mark_delivered && deal.my_role === 'seller') {
    buttons.push(
      <ConfirmAction key="delivered" label="Mark as delivered" icon="house-check" variant="outline-primary"
        confirmTitle="Has the buyer received the item?" confirmLabel="Yes, it was delivered"
        confirmText="The buyer's inspection time starts now. If they don't respond in time, you are paid automatically."
        run={actions.delivered(deal)} onDone={onUpdated} success="Delivery recorded." />,
    )
  }
  if (deal.can_dispute && deal.my_role === 'buyer' && ['shipped', 'awaiting_confirmation'].includes(deal.status)) {
    buttons.push(
      <Link key="dispute" to={`/disputes/new?deal=${deal.reference}`} className="btn btn-outline-danger">
        <i className="bi bi-flag me-1" aria-hidden="true" />Something is wrong
      </Link>,
    )
  }
  return buttons.length ? <div className="d-flex flex-wrap gap-2 align-items-start">{buttons}</div> : null
}

function CancelPanel({ deal, onCancelled }) {
  return (
    <ConfirmAction label="Cancel this deal" icon="x-circle" variant="outline-danger"
      confirmTitle="Cancel this deal?" confirmLabel="Yes, cancel the deal" withReason
      confirmText="Everyone on the deal will see that you cancelled, and your reason. This can't be undone."
      run={(reason) => cancelDeal(deal.reference, reason)} onDone={onCancelled} success="The deal was cancelled." />
  )
}

function ShipmentPanel({ shipment }) {
  return (
    <section className="sd-card sd-panel" aria-labelledby="shipment-title">
      <h2 id="shipment-title" className="sd-panel-title">Delivery</h2>
      <dl className="row small mb-0">
        <dt className="col-sm-5 text-secondary fw-normal">Method</dt>
        <dd className="col-sm-7">{shipment.method_label}</dd>
        {shipment.courier && (<><dt className="col-sm-5 text-secondary fw-normal">Courier</dt><dd className="col-sm-7">{shipment.courier}</dd></>)}
        {shipment.tracking_number && (<><dt className="col-sm-5 text-secondary fw-normal">Tracking number</dt><dd className="col-sm-7 sd-deal-ref">{shipment.tracking_number}</dd></>)}
        {shipment.note && (<><dt className="col-sm-5 text-secondary fw-normal">Seller&apos;s note</dt><dd className="col-sm-7">{shipment.note}</dd></>)}
        <dt className="col-sm-5 text-secondary fw-normal">Dispatched</dt>
        <dd className="col-sm-7">{formatDateTime(shipment.dispatched_at)}</dd>
        <dt className="col-sm-5 text-secondary fw-normal">Delivered</dt>
        <dd className="col-sm-7 mb-0">{shipment.delivered_at ? formatDateTime(shipment.delivered_at) : 'Not yet'}</dd>
      </dl>
    </section>
  )
}

const MONEY_TONE = { success: 'green', pending: 'amber', failed: 'red', cancelled: 'neutral' }

function MoneyRecords({ payment }) {
  const rows = [
    ...payment.attempts.map((p) => ({
      key: p.id, label: 'Paid into SafeDeal', amount: p.amount, status: p.status, statusLabel: p.status_label,
      receipt: p.mpesa_receipt, at: p.completed_at || p.created_at, phone: p.phone, provider: p.provider,
    })),
    ...payment.payouts.map((p, i) => ({
      key: `out-${i}`, label: p.kind_label, amount: p.amount, status: p.status, statusLabel: p.status_label,
      receipt: p.mpesa_receipt, at: p.completed_at || p.created_at, phone: p.phone, provider: p.provider,
    })),
  ]
  if (!rows.length) return null
  return (
    <ul className="sd-money-list">
      {rows.map((r) => (
        <li key={r.key}>
          <div className="d-flex justify-content-between gap-2">
            <span className="fw-semibold">{r.label}</span>
            <span className="sd-figure">{formatKES(r.amount)}</span>
          </div>
          <div className="sd-money-list__meta">
            <span className={`sd-dot is-${MONEY_TONE[r.status] ?? 'neutral'}`} aria-hidden="true" />
            {r.statusLabel}
            {r.receipt && <> · {r.provider === 'wallet' ? 'Ref' : 'M-Pesa'} <span className="sd-deal-ref">{r.receipt}</span></>}
            {r.phone && <> · {r.phone}</>}
            {' · '}{formatDateTime(r.at)}
            {r.provider === 'simulated' && <> · <em>test mode</em></>}
            {r.provider === 'wallet' && <> · to your <Link to="/wallet">SafeDeal wallet</Link></>}
          </div>
        </li>
      ))}
    </ul>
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
  const isAgent = deal.my_role === 'agent'

  return (
    <>
      <p className="mb-2"><Link to="/transactions"><i className="bi bi-arrow-left me-1" aria-hidden="true" />My transactions</Link></p>
      {location.state?.fromLink && deal.status === 'pending_acceptance' && (
        <FormAlert type="success">Deal sent. You&apos;ll be notified when it is accepted, then you can pay by M-Pesa.</FormAlert>
      )}
      {location.state?.created && deal.status === 'pending_acceptance' && deal.invite_links.length > 0 && (
        <FormAlert type="success">
          Deal created. Now send the invitation {deal.invite_links.length > 1 ? 'links' : 'link'} below.
        </FormAlert>
      )}

      <div className="sd-page-header">
        <div>
          <div className="sd-deal-head">
            <h1 className="mb-0">{deal.title}</h1>
            <StatusBadge status={deal.status} />
          </div>
          <p><span className="sd-deal-ref">{deal.reference}</span> · You are the {deal.my_role} · Created {formatDateTime(deal.created_at)}</p>
        </div>
      </div>

      <div className="row g-3">
        <div className="col-lg-7 d-flex flex-column gap-3">
          <DealProgress deal={deal} />

          {step && (
            <section className={`sd-card sd-panel sd-next-step ${step.done ? 'is-done' : ''}`} aria-labelledby="next-title">
              <h2 id="next-title">{step.title}</h2>
              <p>{step.text}</p>
              {step.deadline && <Deadline label={step.deadline[0]} at={step.deadline[1]} />}
              {deal.invite_links.length > 0 && <div className="mt-3"><ShareLinks deal={deal} /></div>}
              <div className="mt-3"><StepActions deal={deal} onUpdated={setDeal} reload={load} /></div>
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

          {deal.shipment && <ShipmentPanel shipment={deal.shipment} />}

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
            <h2 id="money-title" className="sd-panel-title">Money</h2>
            <FeeBreakdown amount={deal.amount} fees={deal.fees} feePercent={deal.fee_percent} highlight={deal.my_side} />
            {deal.payment && <MoneyRecords payment={deal.payment} />}
            {deal.payment?.mode === 'simulated' && (
              <p className="sd-demo-note">Test mode: no real money moves.</p>
            )}
          </section>

          {deal.seller_invitation && <InvitationPanel invitation={deal.seller_invitation} />}

          <section className="sd-card sd-panel" aria-labelledby="people-title">
            <h2 id="people-title" className="sd-panel-title">People</h2>
            <Party role="Buyer" person={deal.buyer} isMe={deal.my_role === 'buyer'} />
            <Party role="Seller" person={deal.seller} isMe={deal.my_role === 'seller'} />
            {deal.agent && <Party role="Agent" person={deal.agent} isMe={isAgent} />}
          </section>

          {deal.can_cancel && <div><CancelPanel deal={deal} onCancelled={setDeal} /></div>}

          {deal.dispute && (
            <section className="sd-card sd-panel" aria-labelledby="dispute-title">
              <h2 id="dispute-title" className="sd-panel-title">Dispute</h2>
              <p className="sd-field-help">A dispute was opened on this deal ({deal.dispute.reference}).</p>
              <Link to={`/disputes/${deal.dispute.reference}`} className="btn btn-outline-primary btn-sm">View the dispute</Link>
            </section>
          )}
          {deal.can_dispute && !(deal.my_role === 'buyer' && ['shipped', 'awaiting_confirmation'].includes(deal.status)) && (
            <section className="sd-card sd-panel" aria-labelledby="problem-title">
              <h2 id="problem-title" className="sd-panel-title">Problem with this deal?</h2>
              <p className="sd-field-help">If something went wrong, open a dispute. The payment stays frozen until SafeDeal decides.</p>
              <Link to={`/disputes/new?deal=${deal.reference}`} className="btn btn-outline-danger btn-sm">
                <i className="bi bi-flag me-1" aria-hidden="true" /> Open a dispute
              </Link>
            </section>
          )}
        </div>
      </div>
    </>
  )
}
