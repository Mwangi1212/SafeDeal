import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { parseApiError } from '../../api/errors.js'
import { fetchWallet, fetchWalletHistory, withdraw } from '../../api/wallet.js'
import FormAlert from '../../components/forms/FormAlert.jsx'
import EmptyState from '../../components/ui/EmptyState.jsx'
import { LoadingRegion, SkeletonText } from '../../components/ui/Skeleton.jsx'
import { useAuth } from '../../context/AuthContext.jsx'
import { useToast } from '../../context/ToastContext.jsx'
import useCountUp from '../../hooks/useCountUp.js'
import useHiddenBalance, { HIDDEN_AMOUNT } from '../../hooks/useHiddenBalance.js'
import usePagedList from '../../hooks/usePagedList.js'
import usePageTitle from '../../hooks/usePageTitle.js'
import { formatKES } from '../../utils/format.js'
import '../../components/transactions/transactions.css'
import './activity.css'
import './wallet.css'

/**
 * Wallet: balances, where the money is, totals, withdrawals and history.
 *
 * Only "Available" can be withdrawn. Protected funds (a buyer's money held on
 * a deal), money held for a seller, pending releases and refunds, and
 * withdrawals in progress are shown separately and can't be spent. Every
 * figure comes from the server's ledger; this page never calculates or
 * sends a balance.
 */

// The money buckets, in the order and colours used by the bar and the tiles.
const BUCKETS = [
  { key: 'available', label: 'Available', icon: 'wallet2', tone: 'orange', hint: 'Yours to withdraw.' },
  { key: 'protected', label: 'Protected funds', icon: 'shield-lock', tone: 'sage', hint: 'Your payments held on deals you are buying.' },
  { key: 'incoming_protected', label: 'Held for you', icon: 'safe2', tone: 'gold', hint: "Buyers' payments on deals you sell. Yours once released." },
  { key: 'pending_releases', label: 'Pending releases', icon: 'hourglass-split', tone: 'plum', hint: 'Released by a deal, waiting for confirmation.' },
  { key: 'pending_refunds', label: 'Pending refunds', icon: 'arrow-counterclockwise', tone: 'clay', hint: 'On their way back to your available balance.' },
  { key: 'withdrawing', label: 'Withdrawing', icon: 'send', tone: 'cocoa', hint: 'Asked for, not yet confirmed sent to M-Pesa.' },
]

const KIND_LOOK = {
  payment_received: { icon: 'phone', tone: 'cocoa' },
  funds_protected: { icon: 'shield-lock', tone: 'sage' },
  payment_failed: { icon: 'x-circle', tone: 'clay' },
  late_payment_credited: { icon: 'wallet2', tone: 'orange' },
  release_initiated: { icon: 'hourglass-split', tone: 'plum' },
  release_confirmed: { icon: 'cash-coin', tone: 'orange' },
  fee_charged: { icon: 'receipt', tone: 'cocoa' },
  refund_initiated: { icon: 'arrow-counterclockwise', tone: 'clay' },
  refund_confirmed: { icon: 'arrow-return-left', tone: 'sage' },
  withdrawal_initiated: { icon: 'send', tone: 'gold' },
  withdrawal_confirmed: { icon: 'check2-circle', tone: 'sage' },
  withdrawal_failed: { icon: 'exclamation-triangle', tone: 'clay' },
}

const NAIROBI = 'Africa/Nairobi'
const DAY_KEY = new Intl.DateTimeFormat('en-CA', { timeZone: NAIROBI })
const DAY_LABEL = new Intl.DateTimeFormat('en-KE', { weekday: 'long', day: 'numeric', month: 'long', timeZone: NAIROBI })
const TIME = new Intl.DateTimeFormat('en-KE', { hour: 'numeric', minute: '2-digit', timeZone: NAIROBI })

function groupByDay(items) {
  const today = DAY_KEY.format(new Date())
  const yesterday = DAY_KEY.format(new Date(Date.now() - 86400000))
  const groups = []
  for (const item of items) {
    const key = DAY_KEY.format(new Date(item.created_at))
    const label = key === today ? 'Today' : key === yesterday ? 'Yesterday' : DAY_LABEL.format(new Date(item.created_at))
    const last = groups[groups.length - 1]
    if (last?.key === key) last.items.push(item)
    else groups.push({ key, label, items: [item] })
  }
  return groups
}

function Amount({ value }) {
  const shown = useCountUp(value)
  const [hidden] = useHiddenBalance()
  return <>{hidden ? HIDDEN_AMOUNT : formatKES(shown)}</>
}

/** A plain amount that respects the show/hide choice. */
function Money({ value }) {
  const [hidden] = useHiddenBalance()
  return <>{hidden ? HIDDEN_AMOUNT : formatKES(value)}</>
}

/** The eye button: hide or show money amounts. */
function EyeToggle({ className = 'sd-eye' }) {
  const [hidden, toggle] = useHiddenBalance()
  return (
    <button type="button" className={className} onClick={toggle} aria-pressed={hidden}
      title={hidden ? 'Show balance' : 'Hide balance'}>
      <i className={`bi bi-${hidden ? 'eye-slash' : 'eye'}`} aria-hidden="true" />
      <span className="visually-hidden">{hidden ? 'Show balance' : 'Hide balance'}</span>
    </button>
  )
}

/** The bank-card style hero: available balance and the withdraw form. */
function WalletCard({ wallet, user, onWithdrawn }) {
  const toast = useToast()
  const [amount, setAmount] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const available = Number(wallet.available)
  const phone = user?.phone_number?.startsWith('+254')
    ? `0${user.phone_number.slice(4, 7)} ••• ${user.phone_number.slice(-3)}`
    : user?.phone_number || 'No phone number'

  const submit = async (event) => {
    event.preventDefault()
    const value = Number(amount)
    if (!Number.isInteger(value) || value <= 0) { setError('Enter a whole number of shillings.'); return }
    if (value > available) { setError(`You can withdraw at most ${formatKES(available)}.`); return }
    setBusy(true)
    setError('')
    try {
      const result = await withdraw(value)
      const w = result.withdrawal
      toast.success(w.status === 'success'
        ? `${formatKES(w.amount)} sent to ${w.phone}.`
        : `Withdrawal of ${formatKES(w.amount)} requested. You'll be notified when it is sent.`)
      setAmount('')
      onWithdrawn(result.wallet)
    } catch (err) {
      setError(parseApiError(err).formError)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="sd-wcard" aria-labelledby="wcard-title">
      <span className="sd-wcard__orb sd-wcard__orb--1" aria-hidden="true" />
      <span className="sd-wcard__orb sd-wcard__orb--2" aria-hidden="true" />
      <div className="sd-wcard__top">
        <span className="sd-wcard__brand"><i className="bi bi-shield-check" aria-hidden="true" /> SafeDeal Wallet</span>
        <span className="d-flex align-items-center gap-2">
          <EyeToggle />
          <span className="sd-wcard__chip" aria-hidden="true" />
        </span>
      </div>
      <p id="wcard-title" className="sd-wcard__label">Available balance</p>
      <p className="sd-wcard__value sd-figure"><Amount value={wallet.available} /></p>
      <div className="sd-wcard__meta">
        <span>{user?.first_name} {user?.last_name}</span>
        <span><i className="bi bi-phone" aria-hidden="true" /> {phone}</span>
      </div>

      <div className="sd-wcard__withdraw">
        {wallet.withdraw_blocked_reason ? (
          <p className="mb-0 small"><i className="bi bi-info-circle me-1" aria-hidden="true" />{wallet.withdraw_blocked_reason}</p>
        ) : (
          <form onSubmit={submit} noValidate>
            {error && <p className="sd-wcard__error" role="alert">{error}</p>}
            <label htmlFor="withdraw-amount" className="form-label small fw-semibold mb-1">Withdraw to M-Pesa</label>
            <div className="sd-wcard__row">
              <input id="withdraw-amount" className="form-control" inputMode="numeric" type="number"
                min={wallet.min_withdrawal} max={available} step="1" value={amount}
                onChange={(e) => setAmount(e.target.value)} placeholder="Amount in KES" />
              <button type="button" className="btn sd-wcard__ghost" onClick={() => setAmount(String(available))}>All</button>
              <button type="submit" className="btn sd-wcard__go" disabled={busy}>
                {busy ? 'Sending…' : <>Withdraw <i className="bi bi-arrow-right" aria-hidden="true" /></>}
              </button>
            </div>
            <p className="sd-wcard__note">Only to your own number. Change it in your <Link to="/profile">profile</Link>.</p>
          </form>
        )}
      </div>
    </section>
  )
}

/** One horizontal bar showing how the user's money is split between buckets. */
function MoneyMap({ wallet }) {
  const [hidden] = useHiddenBalance()
  const parts = BUCKETS.map((b) => ({ ...b, value: Number(wallet[b.key]) })).filter((b) => b.value > 0)
  const total = parts.reduce((sum, b) => sum + b.value, 0)
  return (
    <section className="sd-card sd-panel sd-moneymap" aria-labelledby="moneymap-title">
      <div className="d-flex justify-content-between align-items-baseline flex-wrap gap-2">
        <h2 id="moneymap-title" className="sd-panel-title mb-0">Where your money is</h2>
        <span className="sd-moneymap__total sd-figure"><Money value={total} /> <small>in total</small></span>
      </div>
      {total > 0 ? (
        <>
          <div className="sd-moneymap__bar" role="img"
            aria-label={parts.map((p) => `${p.label} ${hidden ? 'hidden' : formatKES(p.value)}`).join(', ')}>
            {parts.map((p) => (
              <span key={p.key} className={`is-${p.tone}`} style={{ flexGrow: p.value }} title={hidden ? p.label : `${p.label}: ${formatKES(p.value)}`} />
            ))}
          </div>
          <ul className="sd-moneymap__legend">
            {parts.map((p) => (
              <li key={p.key}>
                <span className={`sd-moneymap__dot is-${p.tone}`} aria-hidden="true" />
                {p.label} <strong className="sd-figure">{Math.round((p.value / total) * 100)}%</strong>
              </li>
            ))}
          </ul>
        </>
      ) : (
        <p className="text-secondary mb-0 mt-2">Nothing yet. Money appears here as soon as a deal is paid.</p>
      )}
      <p className="sd-moneymap__rule">
        <i className="bi bi-lock-fill" aria-hidden="true" /> Only <strong>Available</strong> can be withdrawn. Protected and
        pending money stays locked until its deal is settled.
      </p>
    </section>
  )
}

function Bucket({ bucket, value }) {
  return (
    <article className={`sd-bucket is-${bucket.tone}`}>
      <span className="sd-bucket__icon" aria-hidden="true"><i className={`bi bi-${bucket.icon}`} /></span>
      <div>
        <p className="sd-bucket__label">{bucket.label}</p>
        <p className="sd-bucket__value sd-figure"><Amount value={value} /></p>
        <p className="sd-bucket__hint">{bucket.hint}</p>
      </div>
    </article>
  )
}

const TOTALS = [
  { key: 'released_to_me', label: 'Released to you', icon: 'cash-coin', tone: 'orange' },
  { key: 'refunds_received', label: 'Refunds received', icon: 'arrow-return-left', tone: 'sage' },
  { key: 'fees_paid', label: 'Transaction fees paid', icon: 'receipt', tone: 'cocoa' },
  { key: 'withdrawn', label: 'Withdrawn to M-Pesa', icon: 'phone', tone: 'gold' },
]

function HistoryItem({ item }) {
  const look = KIND_LOOK[item.kind] ?? { icon: 'circle', tone: 'cocoa' }
  return (
    <li className="sd-wledger__item">
      <span className={`sd-wledger__icon is-${look.tone}`} aria-hidden="true"><i className={`bi bi-${look.icon}`} /></span>
      <div className="sd-wledger__body">
        <p className="sd-wledger__title">{item.label}</p>
        {item.deal && (
          <p className="sd-wledger__deal">
            <Link to={`/transactions/${item.deal.reference}`}>{item.deal.title}</Link>
            <span className="sd-deal-ref">{item.deal.reference}</span>
          </p>
        )}
        {item.memo && <p className="sd-wledger__memo">{item.memo}</p>}
        {item.changes.length > 0 && (
          <ul className="sd-ledger-changes">
            {item.changes.map((c) => (
              <li key={c.account} className={Number(c.amount) > 0 ? 'is-in' : 'is-out'}>
                {c.label} {Number(c.amount) > 0 ? '+' : '−'}{formatKES(Math.abs(Number(c.amount)))}
              </li>
            ))}
          </ul>
        )}
      </div>
      <time className="sd-wledger__time" dateTime={item.created_at}>{TIME.format(new Date(item.created_at))}</time>
    </li>
  )
}

export default function WalletPage() {
  usePageTitle('Wallet')
  const { user } = useAuth()
  const [wallet, setWallet] = useState(null)
  const [error, setError] = useState('')
  const history = usePagedList((page) => fetchWalletHistory(page), [])

  const load = useCallback(() => {
    fetchWallet().then(setWallet).catch((err) => setError(parseApiError(err).formError))
  }, [])
  useEffect(load, [load])

  const afterWithdraw = (updated) => {
    setWallet(updated)
    history.reload()
  }

  return (
    <>
      <div className="sd-page-header">
        <div>
          <h1>Wallet</h1>
          <p>Your money on SafeDeal, calculated from a permanent ledger of every movement.</p>
        </div>
      </div>

      <FormAlert>{error}</FormAlert>
      {!wallet && !error && <LoadingRegion label="Loading your wallet…"><div className="sd-card p-4"><SkeletonText lines={4} /></div></LoadingRegion>}

      {wallet && (
        <>
          <div className="row g-3 mb-3">
            <div className="col-xl-5"><WalletCard wallet={wallet} user={user} onWithdrawn={afterWithdraw} /></div>
            <div className="col-xl-7"><MoneyMap wallet={wallet} /></div>
          </div>

          <div className="sd-buckets mb-3">
            {BUCKETS.slice(1).map((b) => <Bucket key={b.key} bucket={b} value={wallet[b.key]} />)}
          </div>

          <section className="sd-wtotals mb-4" aria-label="Totals">
            <article className="sd-wtotal is-featured">
              <span className="sd-wtotal__icon"><i className="bi bi-patch-check" aria-hidden="true" /></span>
              <p className="sd-wtotal__label">Completed transactions</p>
              <p className="sd-wtotal__value sd-figure">{wallet.completed_count}</p>
              <p className="sd-wtotal__sub sd-figure"><Money value={wallet.completed_value} /> in value</p>
            </article>
            {TOTALS.map((t) => (
              <article key={t.key} className={`sd-wtotal is-${t.tone}`}>
                <span className="sd-wtotal__icon"><i className={`bi bi-${t.icon}`} aria-hidden="true" /></span>
                <p className="sd-wtotal__label">{t.label}</p>
                <p className="sd-wtotal__value sd-figure"><Money value={wallet[t.key]} /></p>
              </article>
            ))}
          </section>
        </>
      )}

      <section aria-labelledby="ledger-title">
        <div className="d-flex align-items-baseline justify-content-between mb-2">
          <h2 id="ledger-title" className="h5 mb-0">Wallet history</h2>
          <span className="small text-secondary"><i className="bi bi-lock me-1" aria-hidden="true" />Permanent record</span>
        </div>
        <FormAlert>{history.error}</FormAlert>
        {history.items === null && !history.error && (
          <LoadingRegion label="Loading history…"><div className="sd-card p-4"><SkeletonText lines={5} /></div></LoadingRegion>
        )}
        {history.items?.length === 0 && (
          <EmptyState icon="wallet2" title="No money movements yet" className="sd-card">
            Payments, protected funds, releases, refunds, fees and withdrawals will appear here.
          </EmptyState>
        )}
        {history.items?.length > 0 && groupByDay(history.items).map((group) => (
          <div key={group.key} className="sd-wledger">
            <h3 className="sd-wledger__day">{group.label}</h3>
            <ol className="sd-card sd-wledger__list">
              {group.items.map((item) => <HistoryItem key={item.id} item={item} />)}
            </ol>
          </div>
        ))}
        {history.hasMore && (
          <div className="text-center mt-3">
            <button type="button" className="btn btn-outline-primary" onClick={history.loadMore} disabled={history.loadingMore}>
              {history.loadingMore ? 'Loading…' : 'Show more'}
            </button>
          </div>
        )}
      </section>
    </>
  )
}
