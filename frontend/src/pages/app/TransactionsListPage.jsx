import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { parseApiError } from '../../api/errors.js'
import { fetchDeals } from '../../api/transactions.js'
import FormAlert from '../../components/forms/FormAlert.jsx'
import EmptyState from '../../components/ui/EmptyState.jsx'
import { LoadingRegion, SkeletonText } from '../../components/ui/Skeleton.jsx'
import StatusBadge from '../../components/ui/StatusBadge.jsx'
import { useAuth } from '../../context/AuthContext.jsx'
import usePageTitle from '../../hooks/usePageTitle.js'
import { formatDate, formatKES, timeLeft } from '../../utils/format.js'
import '../../components/transactions/transactions.css'

const TABS = [
  { key: 'open', label: 'Active' },
  { key: 'closed', label: 'Closed' },
  { key: undefined, label: 'All' },
]

const EMPTY_TEXT = {
  open: 'Deals you create or accept appear here until they are finished.',
  closed: 'Finished, cancelled and expired deals appear here.',
  undefined: 'When you buy or sell through SafeDeal, your deals appear here.',
}

function DealRow({ deal }) {
  // The agent sees both people; a buyer or seller sees the other side.
  const others = deal.my_role === 'agent'
    ? [['Buyer', deal.buyer], ['Seller', deal.seller]]
    : [deal.my_role === 'buyer' ? ['Seller', deal.seller] : ['Buyer', deal.buyer]]
  const left = deal.deadline ? timeLeft(deal.deadline) : ''
  return (
    <li>
      <Link to={`/transactions/${deal.reference}`} className="sd-card sd-deal-row">
        <div>
          <p className="sd-deal-row__title">{deal.title}</p>
          <p className="sd-deal-row__meta">
            <span className="sd-deal-ref">{deal.reference}</span>
            <span>You are the {deal.my_role}</span>
            {others.map(([role, person]) => <span key={role}>{role}: {person ? person.name : 'not joined yet'}</span>)}
            <span>Created {formatDate(deal.created_at)}</span>
            {left && <span><i className="bi bi-clock me-1" aria-hidden="true" />{left} left</span>}
          </p>
        </div>
        <p className="sd-deal-row__amount sd-figure">{formatKES(deal.amount)}</p>
        <div className="sd-deal-row__side"><StatusBadge status={deal.status} /></div>
      </Link>
    </li>
  )
}

export default function TransactionsListPage() {
  usePageTitle('My transactions')
  const { user } = useAuth()
  const [tab, setTab] = useState('open')
  const [deals, setDeals] = useState(null)
  const [next, setNext] = useState(null)
  const [page, setPage] = useState(1)
  const [error, setError] = useState('')
  const [loadingMore, setLoadingMore] = useState(false)

  useEffect(() => {
    let alive = true
    setDeals(null)
    setError('')
    fetchDeals(tab, 1)
      .then((data) => { if (alive) { setDeals(data.results); setNext(data.next); setPage(1) } })
      .catch((err) => { if (alive) setError(parseApiError(err).formError) })
    return () => { alive = false }
  }, [tab])

  const loadMore = async () => {
    setLoadingMore(true)
    try {
      const data = await fetchDeals(tab, page + 1)
      setDeals((current) => [...current, ...data.results])
      setNext(data.next)
      setPage(page + 1)
    } catch (err) {
      setError(parseApiError(err).formError)
    } finally {
      setLoadingMore(false)
    }
  }

  const canCreate = user?.role !== 'agent'

  return (
    <>
      <div className="sd-page-header">
        <div>
          <h1>My transactions</h1>
          <p>Every deal you are part of, as a buyer, a seller or an agent.</p>
        </div>
        {canCreate && (
          <Link to="/transactions/new" className="btn btn-primary">
            <i className="bi bi-plus-lg me-1" aria-hidden="true" /> New transaction
          </Link>
        )}
      </div>

      <div className="sd-deal-tabs" role="tablist" aria-label="Filter transactions">
        {TABS.map((t) => (
          <button key={t.label} type="button" role="tab" aria-selected={tab === t.key} onClick={() => setTab(t.key)}>
            {t.label}
          </button>
        ))}
      </div>

      <FormAlert>{error}</FormAlert>

      {deals === null && !error && (
        <LoadingRegion label="Loading your transactions…">
          {[0, 1, 2].map((i) => <div key={i} className="sd-card p-3 mb-2"><SkeletonText lines={2} /></div>)}
        </LoadingRegion>
      )}

      {deals?.length === 0 && (
        <EmptyState
          icon="arrow-left-right"
          title={tab === 'closed' ? 'No closed transactions' : 'No transactions yet'}
          className="sd-card"
          action={canCreate && tab !== 'closed'
            ? <Link to="/transactions/new" className="btn btn-primary">Create your first transaction</Link>
            : null}
        >
          {EMPTY_TEXT[tab]}
        </EmptyState>
      )}

      {deals?.length > 0 && (
        <>
          <ul className="sd-deal-list">
            {deals.map((deal) => <DealRow key={deal.reference} deal={deal} />)}
          </ul>
          {next && (
            <div className="text-center mt-3">
              <button type="button" className="btn btn-outline-primary" onClick={loadMore} disabled={loadingMore}>
                {loadingMore ? 'Loading…' : 'Show more'}
              </button>
            </div>
          )}
        </>
      )}
    </>
  )
}
