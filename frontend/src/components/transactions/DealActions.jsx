import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'

import { parseApiError } from '../../api/errors.js'
import { fetchPayment, payFromWallet, simulatePayment, startPayment } from '../../api/payments.js'
import { confirmReceipt, markDelivered, markDispatched, refundBuyer } from '../../api/transactions.js'
import { useAuth } from '../../context/AuthContext.jsx'
import { useToast } from '../../context/ToastContext.jsx'
import { formatKES } from '../../utils/format.js'
import FormAlert from '../forms/FormAlert.jsx'

/**
 * The buttons that move a deal forward. Each one is shown only when the
 * server says this person may use it (the deal's can_* flags), and the
 * server checks again when it is pressed. Every action returns the updated
 * deal, which the page shows straight away.
 */

/** "+254712345678" -> "0712 345 678" for the phone box. */
function localPhone(e164) {
  if (!e164?.startsWith('+254') || e164.length !== 13) return e164 || ''
  const local = `0${e164.slice(4)}`
  return `${local.slice(0, 4)} ${local.slice(4, 7)} ${local.slice(7)}`
}

const POLL_MS = 4000
const POLL_LIMIT_MS = 3 * 60 * 1000

/** Buyer: pay the deal's total by M-Pesa (STK Push), then wait for the PIN. */
export function PayPanel({ deal, onUpdated }) {
  const { user } = useAuth()
  const toast = useToast()
  const [phone, setPhone] = useState(localPhone(user?.phone_number))
  const [payment, setPayment] = useState(deal.payment.pending)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const started = useRef(Date.now())
  const simulated = deal.payment.mode === 'simulated'
  const total = deal.fees.buyer_pays
  const inWallet = Number(deal.payment.wallet_available ?? 0)
  const walletCovers = inWallet >= Number(total)

  const payWithWallet = async () => {
    setBusy(true)
    setError('')
    try {
      const updated = await payFromWallet(deal.reference)
      toast.success('Paid from your wallet. The seller has been told to send the item.')
      onUpdated(updated)
    } catch (err) {
      setError(parseApiError(err).formError || 'The payment could not be made.')
      setBusy(false)
    }
  }

  // While a real prompt is open, ask the server every few seconds. The server
  // asks Safaricom when the callback is late.
  useEffect(() => {
    if (!payment || payment.status !== 'pending' || simulated) return undefined
    started.current = Date.now()
    const timer = setInterval(async () => {
      try {
        const latest = await fetchPayment(payment.id)
        if (latest.status !== 'pending' || Date.now() - started.current > POLL_LIMIT_MS) {
          clearInterval(timer)
          setPayment(latest)
          if (latest.status === 'success') onUpdated()
        }
      } catch {
        /* a dropped request: try again on the next tick */
      }
    }, POLL_MS)
    return () => clearInterval(timer)
  }, [payment, simulated, onUpdated])

  const pay = async (event) => {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      setPayment(await startPayment(deal.reference, phone))
    } catch (err) {
      setError(parseApiError(err).formError || 'The payment could not be started.')
    } finally {
      setBusy(false)
    }
  }

  const simulate = async (approve) => {
    setBusy(true)
    try {
      const updated = await simulatePayment(payment.id, approve)
      if (approve) {
        toast.success('Payment secured. The seller has been told to send the item.')
        onUpdated(updated)
      } else {
        setPayment({ ...payment, status: 'cancelled', message: 'You declined the payment.' })
      }
    } catch (err) {
      setError(parseApiError(err).formError)
    } finally {
      setBusy(false)
    }
  }

  if (payment?.status === 'pending') {
    return (
      <div className="sd-pay is-waiting" role="status" aria-live="polite">
        <div className="sd-pay__phone"><i className="bi bi-phone-vibrate" aria-hidden="true" /></div>
        <div>
          <h3 className="h6 mb-1">Check your phone</h3>
          {simulated ? (
            <>
              <p className="small mb-2">
                Test mode: approve or cancel the payment of <strong>{formatKES(payment.amount)}</strong>.
              </p>
              <div className="d-flex flex-wrap gap-2">
                <button type="button" className="btn btn-success btn-sm" onClick={() => simulate(true)} disabled={busy}>
                  <i className="bi bi-check2 me-1" aria-hidden="true" />Enter PIN and pay
                </button>
                <button type="button" className="btn btn-outline-secondary btn-sm" onClick={() => simulate(false)} disabled={busy}>
                  Cancel the prompt
                </button>
              </div>
            </>
          ) : (
            <p className="small mb-0">
              Enter your M-Pesa PIN on {payment.phone} to pay <strong>{formatKES(payment.amount)}</strong>.
              <span className="sd-pay__spinner" aria-hidden="true" />
            </p>
          )}
        </div>
      </div>
    )
  }

  return (
    <form onSubmit={pay} className="sd-pay" noValidate>
      {payment && payment.status !== 'success' && (
        <FormAlert type="warning">
          {payment.status === 'cancelled' ? 'The payment was cancelled.' : 'The payment did not go through.'}
          {payment.message ? ` ${payment.message}` : ' You can try again.'}
        </FormAlert>
      )}
      <FormAlert>{error}</FormAlert>
      {walletCovers && (
        <div className="sd-pay__wallet">
          <p className="small mb-2">
            <i className="bi bi-wallet2 me-1" aria-hidden="true" />Your wallet has <strong>{formatKES(inWallet)}</strong>.
          </p>
          <button type="button" className="btn btn-primary" onClick={payWithWallet} disabled={busy}>
            {busy ? 'Paying…' : `Pay ${formatKES(total)} from wallet`}
          </button>
          <p className="sd-pay__or"><span>or pay by M-Pesa</span></p>
        </div>
      )}
      {!walletCovers && inWallet > 0 && (
        <p className="sd-field-help">
          Your wallet has {formatKES(inWallet)}, not enough for this deal. <Link to="/wallet?action=deposit">Deposit more</Link> or pay by M-Pesa below.
        </p>
      )}
      <label htmlFor="mpesa-phone" className="form-label small fw-semibold">M-Pesa phone number</label>
      <div className="sd-pay__row">
        <input id="mpesa-phone" className="form-control" inputMode="tel" autoComplete="tel" value={phone}
          onChange={(e) => setPhone(e.target.value)} placeholder="0712 345 678" required />
        <button type="submit" className="btn btn-success" disabled={busy}>
          <i className="bi bi-phone me-1" aria-hidden="true" />{busy ? 'Sending…' : `Pay ${formatKES(total)}`}
        </button>
      </div>
      <p className="sd-field-help mb-0">You&apos;ll get an M-Pesa prompt on this phone.</p>
    </form>
  )
}

const METHODS = [
  { value: 'courier', label: 'Courier or parcel service', icon: 'truck' },
  { value: 'in_person', label: 'Handed over in person', icon: 'people' },
  { value: 'digital', label: 'Digital delivery or service', icon: 'cloud-arrow-up' },
]

/** Seller: record how the item was sent. */
export function DispatchPanel({ deal, onUpdated }) {
  const toast = useToast()
  const [values, setValues] = useState({ method: 'courier', courier: '', tracking_number: '', note: '' })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const set = (e) => setValues((v) => ({ ...v, [e.target.name]: e.target.value }))

  const submit = async (event) => {
    event.preventDefault()
    if (values.method === 'courier' && !values.courier.trim()) {
      setError("Enter the courier's name.")
      return
    }
    setBusy(true)
    setError('')
    try {
      onUpdated(await markDispatched(deal.reference, values))
      toast.success('Dispatch recorded. The buyer has been told.')
    } catch (err) {
      setError(parseApiError(err).formError)
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} noValidate className="sd-dispatch">
      <FormAlert>{error}</FormAlert>
      <fieldset className="sd-choice mb-2">
        <legend className="form-label small fw-semibold">How is it being delivered?</legend>
        <div className="sd-choice__options">
          {METHODS.map((m) => (
            <label key={m.value} className={`sd-choice__option ${values.method === m.value ? 'is-selected' : ''}`}>
              <input type="radio" name="method" value={m.value} checked={values.method === m.value} onChange={set}
                className="visually-hidden" />
              <i className={`bi bi-${m.icon} me-1`} aria-hidden="true" />{m.label}
            </label>
          ))}
        </div>
      </fieldset>
      {values.method === 'courier' && (
        <div className="row g-2 mb-2">
          <div className="col-sm-6">
            <label htmlFor="courier" className="form-label small">Courier</label>
            <input id="courier" name="courier" className="form-control" maxLength={80} value={values.courier}
              onChange={set} placeholder="e.g. G4S, Wells Fargo, Fargo Courier" />
          </div>
          <div className="col-sm-6">
            <label htmlFor="tracking_number" className="form-label small">Tracking number <span className="sd-field-optional">(optional)</span></label>
            <input id="tracking_number" name="tracking_number" className="form-control" maxLength={80}
              value={values.tracking_number} onChange={set} />
          </div>
        </div>
      )}
      <label htmlFor="dispatch-note" className="form-label small">Note for the buyer <span className="sd-field-optional">(optional)</span></label>
      <input id="dispatch-note" name="note" className="form-control mb-3" maxLength={500} value={values.note}
        onChange={set} placeholder="e.g. Parcel collected at 2 pm, expect it tomorrow" />
      <button type="submit" className="btn btn-primary" disabled={busy}>
        <i className="bi bi-box-seam me-1" aria-hidden="true" />{busy ? 'Saving…' : 'Mark as dispatched'}
      </button>
    </form>
  )
}

/**
 * A button that asks "are you sure?" before doing something that can't be
 * undone, optionally with a reason box.
 */
export function ConfirmAction({ label, icon, confirmTitle, confirmText, confirmLabel, run, onDone, success,
  variant = 'primary', withReason = false, reasonLabel = 'Reason' }) {
  const toast = useToast()
  const [open, setOpen] = useState(false)
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const go = async () => {
    setBusy(true)
    setError('')
    try {
      onDone(await run(reason))
      if (success) toast.success(success)
    } catch (err) {
      setError(parseApiError(err).formError)
      setBusy(false)
    }
  }

  if (!open) {
    return (
      <button type="button" className={`btn btn-${variant}`} onClick={() => setOpen(true)}>
        {icon && <i className={`bi bi-${icon} me-1`} aria-hidden="true" />}{label}
      </button>
    )
  }
  return (
    <div className="sd-card p-3" role="group" aria-label={confirmTitle}>
      <h3 className="h6">{confirmTitle}</h3>
      <p className="small text-secondary mb-2">{confirmText}</p>
      <FormAlert>{error}</FormAlert>
      {withReason && (
        <>
          <label htmlFor="action-reason" className="form-label small">{reasonLabel} <span className="sd-field-optional">(optional)</span></label>
          <input id="action-reason" className="form-control mb-2" maxLength={300} value={reason}
            onChange={(e) => setReason(e.target.value)} />
        </>
      )}
      <div className="d-flex flex-wrap gap-2">
        <button type="button" className={`btn btn-${variant} btn-sm`} onClick={go} disabled={busy}>
          {busy ? 'Please wait…' : confirmLabel}
        </button>
        <button type="button" className="btn btn-link btn-sm" onClick={() => setOpen(false)} disabled={busy}>Go back</button>
      </div>
    </div>
  )
}

export const actions = {
  delivered: (deal) => () => markDelivered(deal.reference),
  confirm: (deal) => () => confirmReceipt(deal.reference),
  refund: (deal) => (reason) => refundBuyer(deal.reference, reason),
}
