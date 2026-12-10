import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { parseApiError } from '../../api/errors.js'
import { fetchWallet, fetchWalletHistory, withdraw } from '../../api/wallet.js'
import FormAlert from '../../components/forms/FormAlert.jsx'
import EmptyState from '../../components/ui/EmptyState.jsx'
import { LoadingRegion, SkeletonText } from '../../components/ui/Skeleton.jsx'
import { useAuth } from '../../context/AuthContext.jsx'
import { useToast } from '../../context/ToastContext.jsx'
import usePagedList from '../../hooks/usePagedList.js'
import usePageTitle from '../../hooks/usePageTitle.js'
import { formatDateTime, formatKES } from '../../utils/format.js'
import '../../components/transactions/transactions.css'
import './activity.css'
import './wallet.css'

/**
 * Wallet: balances, totals, withdrawals and the ledger history.
 *
 * Only "Available" can be withdrawn. Protected funds (a buyer's money held on
 * a deal), pending releases and refunds, and withdrawals in progress are
 * shown separately and can't be spent. All figures come from the server's
 * ledger; this page never calculates or sends a balance.
 */

const KIND_LOOK = {
  payment_received: { icon: 'phone', tone: 'cocoa' },
  funds_protected: { icon: 'shield-lock', tone: 'green' },
  payment_failed: { icon: 'x-circle', tone: 'red' },
  late_payment_credited: { icon: 'wallet2', tone: 'green' },
  release_initiated: { icon: 'hourglass-split', tone: 'amber' },
  release_confirmed: { icon: 'cash-coin', tone: 'green' },
  fee_charged: { icon: 'receipt', tone: 'neutral' },
  refund_initiated: { icon: 'arrow-counterclockwise', tone: 'amber' },
  refund_confirmed: { icon: 'arrow-return-left', tone: 'green' },
  withdrawal_initiated: { icon: 'box-arrow-up-right', tone: 'amber' },
  withdrawal_confirmed: { icon: 'check2-circle', tone: 'green' },
  withdrawal_failed: { icon: 'exclamation-triangle', tone: 'red' },
}

function Balance({ label, value, hint, tone, big }) {
  return (
    <article className={`sd-card sd-balance ${tone ? `is-${tone}` : ''} ${big ? 'is-big' : ''}`}>
      <p className="sd-balance__label">{label}</p>
      <p className="sd-balance__value sd-figure">{formatKES(value)}</p>
      {hint && <p className="sd-balance__hint">{hint}</p>}
    </article>
  )
}

function WithdrawForm({ wallet, phone, onDone }) {
  const toast = useToast()
  const [amount, setAmount] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const available = Number(wallet.available)

  if (wallet.withdraw_blocked_reason) {
    return <p className="sd-field-help mb-0">{wallet.withdraw_blocked_reason}</p>
  }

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
      onDone(result.wallet)
    } catch (err) {
      setError(parseApiError(err).formError)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} noValidate className="sd-withdraw">
      <FormAlert>{error}</FormAlert>
      <label htmlFor="withdraw-amount" className="form-label small fw-semibold">Withdraw to M-Pesa</label>
      <div className="sd-pay__row">
        <input id="withdraw-amount" className="form-control" inputMode="numeric" type="number" min={wallet.min_withdrawal}
          max={available} step="1" value={amount} onChange={(e) => setAmount(e.target.value)} placeholder="Amount in KES" />
        <button type="button" className="btn btn-outline-primary" onClick={() => setAmount(String(available))}>All</button>
        <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? 'Sending…' : 'Withdraw'}</button>
      </div>
      <p className="sd-field-help mb-0">
        Sent to your own M-Pesa number, {phone}. To change it, update your <Link to="/profile">profile</Link>.
      </p>
    </form>
  )
}

function HistoryItem({ item }) {
  const look = KIND_LOOK[item.kind] ?? { icon: 'circle', tone: 'neutral' }
  return (
    <li className="sd-history__item">
      <span className={`sd-history__icon sd-history__icon--${look.tone}`} aria-hidden="true">
        <i className={`bi bi-${look.icon}`} />
      </span>
      <div className="sd-history__body">
        <p className="sd-history__line"><strong>{item.label}</strong></p>
        {item.deal && (
          <p className="sd-history__deal">
            <Link to={`/transactions/${item.deal.reference}`}>{item.deal.title}</Link>
            <span className="sd-deal-ref">{item.deal.reference}</span>
          </p>
        )}
        {item.memo && <p className="sd-history__note">{item.memo}</p>}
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
      <div className="sd-history__side">
        <time dateTime={item.created_at}>{formatDateTime(item.created_at)}</time>
      </div>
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

  const phone = user?.phone_number?.startsWith('+254')
    ? `0${user.phone_number.slice(4, 7)} *** ${user.phone_number.slice(-3)}`
    : user?.phone_number

  return (
    <>
      <div className="sd-page-header">
        <div>
          <h1>Wallet</h1>
          <p>Your money on SafeDeal. Only the available balance can be withdrawn.</p>
        </div>
      </div>

      <FormAlert>{error}</FormAlert>
      {!wallet && !error && <LoadingRegion label="Loading your wallet…"><div className="sd-card p-4"><SkeletonText lines={4} /></div></LoadingRegion>}

      {wallet && (
        <>
          <div className="row g-3 mb-3">
            <div className="col-lg-5">
              <section className="sd-card sd-panel sd-wallet-main h-100" aria-labelledby="available-title">
                <p id="available-title" className="sd-balance__label">Available balance</p>
                <p className="sd-wallet-main__value sd-figure">{formatKES(wallet.available)}</p>
                <p className="sd-field-help">Released and refunded money that is yours to withdraw.</p>
                <WithdrawForm wallet={wallet} phone={phone} onDone={afterWithdraw} />
              </section>
            </div>
            <div className="col-lg-7">
              <div className="sd-balance-grid">
                <Balance label="Protected funds" value={wallet.protected} tone="green"
                  hint="Your payments held on deals you are buying. Not spendable." />
                <Balance label="Held for you" value={wallet.incoming_protected} tone="green"
                  hint="Buyers' payments on deals you are selling. Yours once released." />
                <Balance label="Pending releases" value={wallet.pending_releases} tone="amber"
                  hint="Released by a deal, waiting for confirmation." />
                <Balance label="Pending refunds" value={wallet.pending_refunds} tone="amber"
                  hint="Refunds on their way to your available balance." />
                <Balance label="Withdrawals in progress" value={wallet.withdrawing} tone="amber"
                  hint="Asked for, not yet confirmed sent to M-Pesa." />
              </div>
            </div>
          </div>

          <section className="sd-card sd-panel mb-3" aria-labelledby="totals-title">
            <h2 id="totals-title" className="sd-panel-title">Totals</h2>
            <dl className="sd-wallet-totals">
              <div><dt>Completed transactions</dt><dd className="sd-figure">{wallet.completed_count} · {formatKES(wallet.completed_value)}</dd></div>
              <div><dt>Released to you</dt><dd className="sd-figure">{formatKES(wallet.released_to_me)}</dd></div>
              <div><dt>Refunds received</dt><dd className="sd-figure">{formatKES(wallet.refunds_received)}</dd></div>
              <div><dt>Transaction fees paid</dt><dd className="sd-figure">{formatKES(wallet.fees_paid)}</dd></div>
              <div><dt>Withdrawn to M-Pesa</dt><dd className="sd-figure">{formatKES(wallet.withdrawn)}</dd></div>
            </dl>
          </section>
        </>
      )}

      <section aria-labelledby="ledger-title">
        <h2 id="ledger-title" className="h5 mb-2">Wallet history</h2>
        <FormAlert>{history.error}</FormAlert>
        {history.items === null && !history.error && (
          <LoadingRegion label="Loading history…"><div className="sd-card p-4"><SkeletonText lines={5} /></div></LoadingRegion>
        )}
        {history.items?.length === 0 && (
          <EmptyState icon="wallet2" title="No money movements yet" className="sd-card">
            Payments, protected funds, releases, refunds, fees and withdrawals will appear here.
          </EmptyState>
        )}
        {history.items?.length > 0 && (
          <ol className="sd-card sd-history__list">
            {history.items.map((item) => <HistoryItem key={item.id} item={item} />)}
          </ol>
        )}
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
