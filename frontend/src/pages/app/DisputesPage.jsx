import { useState } from 'react'
import { Link } from 'react-router-dom'

import { fetchDisputes } from '../../api/disputes.js'
import FormAlert from '../../components/forms/FormAlert.jsx'
import EmptyState from '../../components/ui/EmptyState.jsx'
import { LoadingRegion, SkeletonText } from '../../components/ui/Skeleton.jsx'
import StatusBadge from '../../components/ui/StatusBadge.jsx'
import { DISPUTE_STATUS } from '../../constants/disputeStatus.js'
import usePagedList from '../../hooks/usePagedList.js'
import usePageTitle from '../../hooks/usePageTitle.js'
import { formatDate, formatKES } from '../../utils/format.js'
import '../../components/dashboard/dashboard.css'
import '../../components/transactions/transactions.css'
import './activity.css'

const TABS = [
  { key: 'active', label: 'Active' },
  { key: 'resolved', label: 'Resolved' },
  { key: undefined, label: 'All' },
]

const STEPS = [
  { icon: 'flag', title: 'You open a dispute', text: 'From the transaction page, once the payment is secured. Say what went wrong and what you are asking for.' },
  { icon: 'lock', title: 'The money is frozen', text: 'Nobody can release or refund the payment while the dispute is open.' },
  { icon: 'chat-left-text', title: 'Both sides explain', text: 'The buyer and the seller add information in one shared thread that SafeDeal staff read.' },
  { icon: 'patch-check', title: 'SafeDeal decides', text: 'A reviewer refunds the buyer or releases the payment to the seller, and explains why.' },
]

function DisputeRow({ dispute }) {
  return (
    <li>
      <Link to={`/disputes/${dispute.reference}`} className="sd-card sd-deal-row">
        <div>
          <p className="sd-deal-row__title">{dispute.deal.title}</p>
          <p className="sd-deal-row__meta">
            <span className="sd-deal-ref">{dispute.reference}</span>
            <span>{dispute.reason_label}</span>
            <span>Opened by {dispute.opened_by_me ? 'you' : `the ${dispute.opened_by_side}`}</span>
            <span>{formatDate(dispute.created_at)}</span>
          </p>
        </div>
        <p className="sd-deal-row__amount sd-figure">{formatKES(dispute.deal.amount)}</p>
        <div className="sd-deal-row__side"><StatusBadge status={dispute.status} statuses={DISPUTE_STATUS} /></div>
      </Link>
    </li>
  )
}

export default function DisputesPage() {
  usePageTitle('Disputes')
  const [tab, setTab] = useState('active')
  const list = usePagedList((page) => fetchDisputes(tab, page), [tab])

  return (
    <>
      <div className="sd-page-header">
        <div>
          <h1>Disputes</h1>
          <p>When a deal goes wrong after payment, SafeDeal holds the money and decides fairly.</p>
        </div>
      </div>

      <div className="row g-3">
        <div className="col-xl-8">
          <div className="sd-deal-tabs" role="tablist" aria-label="Filter disputes">
            {TABS.map((t) => (
              <button key={t.label} type="button" role="tab" aria-selected={tab === t.key} onClick={() => setTab(t.key)}>
                {t.label}
              </button>
            ))}
          </div>

          <FormAlert>{list.error}</FormAlert>

          {list.items === null && !list.error && (
            <LoadingRegion label="Loading your disputes…">
              {[0, 1].map((i) => <div key={i} className="sd-card p-3 mb-2"><SkeletonText lines={2} /></div>)}
            </LoadingRegion>
          )}

          {list.items?.length === 0 && (
            <EmptyState
              icon="shield-check"
              title={tab === 'resolved' ? 'No resolved disputes' : 'No disputes'}
              className="sd-card"
              action={<Link to="/transactions" className="btn btn-outline-primary">Go to my transactions</Link>}
            >
              {tab === 'resolved'
                ? 'Disputes that SafeDeal has decided appear here.'
                : 'Good news: none of your deals is in dispute. If something goes wrong after the payment is secured, open a dispute from that transaction’s page.'}
            </EmptyState>
          )}

          {list.items?.length > 0 && (
            <>
              <ul className="sd-deal-list">
                {list.items.map((d) => <DisputeRow key={d.reference} dispute={d} />)}
              </ul>
              {list.hasMore && (
                <div className="text-center mt-3">
                  <button type="button" className="btn btn-outline-primary" onClick={list.loadMore} disabled={list.loadingMore}>
                    {list.loadingMore ? 'Loading…' : 'Show more'}
                  </button>
                </div>
              )}
            </>
          )}
        </div>

        <aside className="col-xl-4">
          <section className="sd-card sd-panel" aria-labelledby="how-disputes-work">
            <h2 id="how-disputes-work" className="sd-panel-title">How disputes work</h2>
            <ol className="sd-dispute-steps">
              {STEPS.map((s) => (
                <li key={s.title}>
                  <i className={`bi bi-${s.icon}`} aria-hidden="true" />
                  <div><strong>{s.title}</strong><p>{s.text}</p></div>
                </li>
              ))}
            </ol>
            <p className="sd-field-help mb-0">
              Before payment, there is nothing to dispute: you can simply cancel the deal.
              Read the <Link to="/dispute-policy">dispute policy</Link>.
            </p>
          </section>
        </aside>
      </div>
    </>
  )
}
