import { useEffect, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'

import { fetchDeals, fetchSummary } from '../../api/transactions.js'
import { fetchWallet } from '../../api/wallet.js'
import useHiddenBalance, { HIDDEN_AMOUNT } from '../../hooks/useHiddenBalance.js'

import SummaryCard from '../../components/dashboard/SummaryCard.jsx'
import FormAlert from '../../components/forms/FormAlert.jsx'
import EmptyState from '../../components/ui/EmptyState.jsx'
import StatusBadge from '../../components/ui/StatusBadge.jsx'
import { displayName } from '../../components/layout/UserMenu.jsx'
import { useAuth } from '../../context/AuthContext.jsx'
import usePageTitle from '../../hooks/usePageTitle.js'
import { formatKES } from '../../utils/format.js'
import '../../components/transactions/transactions.css'
import './wallet.css'

function greeting() {
  const hour = new Date().getHours()
  if (hour < 12) return 'Good morning'
  if (hour < 17) return 'Good afternoon'
  return 'Good evening'
}

/** Dashboard: counts, the most recent active deals and the getting-started list. */
export default function DashboardPage() {
  usePageTitle('Dashboard')
  const { user } = useAuth()
  const location = useLocation()
  const [summary, setSummary] = useState(null)
  const [recent, setRecent] = useState(null)
  const [wallet, setWallet] = useState(null)
  const [hideMoney, toggleMoney] = useHiddenBalance()
  const money = (value) => (hideMoney ? HIDDEN_AMOUNT : formatKES(value))

  useEffect(() => {
    fetchSummary().then(setSummary).catch(() => setSummary(null))
    fetchDeals('open').then((d) => setRecent(d.results.slice(0, 5))).catch(() => setRecent([]))
    fetchWallet().then(setWallet).catch(() => setWallet(null))
  }, [])

  const canCreate = Boolean(user?.role)
  const isAgent = user?.role === 'agent'
  const count = (key) => (summary ? String(summary[key]) : '–')

  // The money that matters for this person's role, next to the available balance:
  // a buyer sees their payments held on deals, a seller the money held for them.
  // Anyone else (an agent, or no role yet) sees whichever they actually have.
  const PROTECTED = { key: 'protected', label: 'Protected funds', hint: 'Your payments held safely on deals.' }
  const HELD = { key: 'incoming_protected', label: 'Held for you', hint: 'Yours once the buyer confirms delivery.' }
  const walletFigures = !wallet ? []
    : user?.role === 'buyer' ? [PROTECTED]
      : user?.role === 'seller' ? [HELD]
        : [PROTECTED, HELD].filter((f) => Number(wallet[f.key]) > 0)

  const steps = [
    { done: true, title: 'Create your account', text: 'You are signed in and ready to go.' },
    {
      done: Boolean(user?.phone_number),
      title: 'Add your phone number',
      text: user?.phone_number ? 'We can reach you about your deals.' : <>So we can reach you about deals. <Link to="/profile">Add it in your profile</Link>.</>,
    },
    {
      done: canCreate,
      title: 'Choose your role',
      text: canCreate
        ? `You use SafeDeal as ${isAgent ? 'an agent' : `a ${user.role}`}.`
        : <>Buyer, seller or agent. <Link to="/profile">Choose it in your profile</Link>.</>,
    },
    {
      done: Boolean(summary && (summary.active || summary.completed)),
      title: 'Start your first protected transaction',
      text: isAgent
        ? <><Link to="/transactions/new">Arrange a deal</Link> and send the buyer and the seller their links.</>
        : <><Link to="/transactions/new">Create a deal</Link> and send the link to the other side, or open a link someone sent you.</>,
    },
  ]

  return (
    <>
      {location.state?.welcome && (
        <FormAlert type="success">Welcome to SafeDeal, {displayName(user)}! Your account is ready.</FormAlert>
      )}

      <div className="sd-page-header">
        <div>
          <h1>{greeting()}, {displayName(user)}</h1>
          <p>Here is an overview of your transactions.</p>
        </div>
        {canCreate && (
          <Link to="/transactions/new" className="btn btn-primary">
            <i className="bi bi-plus-lg me-1" aria-hidden="true" /> New transaction
          </Link>
        )}
      </div>

      {/* Wallet first: the only place on the dashboard that shows money balances. */}
      {wallet && (
        <section className="sd-wcard sd-dash-wcard mb-4" aria-labelledby="dash-wallet-title">
          <span className="sd-wcard__orb sd-wcard__orb--1" aria-hidden="true" />
          <span className="sd-wcard__orb sd-wcard__orb--2" aria-hidden="true" />
          <div className="sd-wcard__top">
            <span id="dash-wallet-title" className="sd-wcard__brand"><i className="bi bi-shield-check" aria-hidden="true" /> SafeDeal Wallet</span>
            <span className="d-flex align-items-center gap-2">
              <button type="button" className="sd-eye" onClick={toggleMoney} aria-pressed={hideMoney}
                title={hideMoney ? 'Show balance' : 'Hide balance'}>
                <i className={`bi bi-${hideMoney ? 'eye-slash' : 'eye'}`} aria-hidden="true" />
                <span className="visually-hidden">{hideMoney ? 'Show balance' : 'Hide balance'}</span>
              </button>
              <span className="sd-wcard__chip" aria-hidden="true" />
            </span>
          </div>
          <div className="sd-dash-wcard__body">
            <div>
              <p className="sd-wcard__label">Available balance</p>
              <p className="sd-wcard__value sd-figure">{money(wallet.available)}</p>
            </div>
            {walletFigures.length > 0 && (
              <dl className="sd-dash-wcard__figures">
                {walletFigures.map((f) => (
                  <div key={f.key} title={f.hint}><dt>{f.label}</dt><dd className="sd-figure">{money(wallet[f.key])}</dd></div>
                ))}
              </dl>
            )}
            <div className="sd-dash-wcard__links">
              <Link to="/wallet?action=deposit" className="btn sd-wcard__go"><i className="bi bi-plus-circle me-1" aria-hidden="true" />Deposit</Link>
              <Link to="/wallet?action=withdraw" className="btn sd-wcard__go"><i className="bi bi-arrow-up-circle me-1" aria-hidden="true" />Withdraw</Link>
              <Link to="/wallet" className="btn sd-wcard__ghost">Open wallet</Link>
            </div>
          </div>
        </section>
      )}

      <div className="row g-3 mb-4">
        <div className="col-sm-6 col-xl-3"><SummaryCard icon="arrow-left-right" label="Active transactions" value={count('active')} /></div>
        <div className="col-sm-6 col-xl-3"><SummaryCard icon="hourglass-split" tone="amber" label="Awaiting your action" value={count('awaiting_you')} /></div>
        <div className="col-sm-6 col-xl-3"><SummaryCard icon="check-circle" tone="green" label="Completed" value={count('completed')} /></div>
        <div className="col-sm-6 col-xl-3"><SummaryCard icon="exclamation-octagon" tone="red" label="Open disputes" value={count('disputed')} /></div>
      </div>


      <div className="row g-3">
        <div className="col-lg-8">
          {recent?.length > 0 ? (
            <section className="sd-card sd-panel h-100" aria-labelledby="recent-title">
              <div className="d-flex justify-content-between align-items-baseline">
                <h2 id="recent-title" className="sd-panel-title">Active transactions</h2>
                <Link to="/transactions" className="small">See all</Link>
              </div>
              <ul className="list-unstyled mb-0">
                {recent.map((deal) => (
                  <li key={deal.reference} className="sd-party">
                    <Link to={`/transactions/${deal.reference}`} className="d-flex justify-content-between align-items-center gap-2 text-decoration-none">
                      <span>
                        <span className="sd-party__name">{deal.title}</span>
                        <span className="sd-deal-ref">{deal.reference} · you are the {deal.my_role}</span>
                      </span>
                      <span className="text-end">
                        <span className="d-block sd-figure text-body">{formatKES(deal.amount)}</span>
                        <StatusBadge status={deal.status} />
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          ) : (
            <EmptyState
              icon="shield-check"
              title="No active transactions"
              className="sd-card h-100"
              action={canCreate
                ? <Link to="/transactions/new" className="btn btn-primary">Create a transaction</Link>
                : <Link to="/how-it-works" className="btn btn-outline-primary">See how it works</Link>}
            >
              When you buy or sell through SafeDeal, your deals appear here with their status and the
              next step for you to take.
            </EmptyState>
          )}
        </div>
        <div className="col-lg-4">
          <section className="sd-card sd-panel h-100" aria-labelledby="getting-started-title">
            <h2 id="getting-started-title" className="sd-panel-title">Getting started</h2>
            <ol className="sd-checklist-steps">
              {steps.map((step) => (
                <li key={step.title} className={step.done ? 'is-done' : ''}>
                  <span className="sd-check">{step.done && <i className="bi bi-check-lg" aria-hidden="true" />}</span>
                  <div>
                    <strong>{step.title}<span className="visually-hidden">{step.done ? ' (done)' : ' (to do)'}</span></strong>
                    <span className="sd-check-text">{step.text}</span>
                  </div>
                </li>
              ))}
            </ol>
          </section>
        </div>
      </div>
    </>
  )
}
