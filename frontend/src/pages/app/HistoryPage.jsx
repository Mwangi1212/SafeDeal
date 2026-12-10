import { Link } from 'react-router-dom'

import { fetchActivity } from '../../api/transactions.js'
import FormAlert from '../../components/forms/FormAlert.jsx'
import EmptyState from '../../components/ui/EmptyState.jsx'
import { LoadingRegion, SkeletonText } from '../../components/ui/Skeleton.jsx'
import StatusBadge from '../../components/ui/StatusBadge.jsx'
import { useAuth } from '../../context/AuthContext.jsx'
import usePagedList from '../../hooks/usePagedList.js'
import usePageTitle from '../../hooks/usePageTitle.js'
import { formatKES } from '../../utils/format.js'
import '../../components/dashboard/dashboard.css'
import '../../components/transactions/transactions.css'
import './activity.css'

/**
 * History: everything that happened on every deal I am part of, newest
 * first and grouped by day. It reads the same add-only timeline that each
 * deal page shows, so the two always agree.
 */

const ACTION_ICON = {
  created: { icon: 'plus-circle', tone: 'cocoa' },
  accepted: { icon: 'check2-circle', tone: 'green' },
  declined: { icon: 'x-circle', tone: 'neutral' },
  cancelled: { icon: 'x-circle', tone: 'neutral' },
  expired: { icon: 'hourglass-bottom', tone: 'neutral' },
  status_changed: { icon: 'arrow-repeat', tone: 'cocoa' },
  payment_secured: { icon: 'shield-lock', tone: 'green' },
  dispatched: { icon: 'truck', tone: 'cocoa' },
  delivered: { icon: 'house-check', tone: 'cocoa' },
  released: { icon: 'cash-coin', tone: 'green' },
  refund_started: { icon: 'arrow-counterclockwise', tone: 'neutral' },
  payout_sent: { icon: 'phone', tone: 'green' },
  dispute_opened: { icon: 'exclamation-octagon', tone: 'red' },
  dispute_resolved: { icon: 'patch-check', tone: 'green' },
}

const NAIROBI = 'Africa/Nairobi'
const DAY_KEY = new Intl.DateTimeFormat('en-CA', { timeZone: NAIROBI }) // YYYY-MM-DD
const DAY_LABEL = new Intl.DateTimeFormat('en-KE', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', timeZone: NAIROBI })
const TIME = new Intl.DateTimeFormat('en-KE', { hour: 'numeric', minute: '2-digit', timeZone: NAIROBI })

function dayHeading(key, today, yesterday, sample) {
  if (key === today) return 'Today'
  if (key === yesterday) return 'Yesterday'
  return DAY_LABEL.format(new Date(sample))
}

function groupByDay(events) {
  const groups = []
  for (const event of events) {
    const key = DAY_KEY.format(new Date(event.created_at))
    const last = groups[groups.length - 1]
    if (last && last.key === key) last.events.push(event)
    else groups.push({ key, sample: event.created_at, events: [event] })
  }
  return groups
}

function whoDidIt(event) {
  const by = event.by.toLowerCase()
  if (by === event.deal.my_side) return 'by you'
  if (by === 'buyer' || by === 'seller' || by === 'agent') return `by the ${by}`
  return event.by // "SafeDeal", "SafeDeal staff"
}

function Entry({ event }) {
  const look = ACTION_ICON[event.action] ?? { icon: 'circle', tone: 'neutral' }
  return (
    <li className="sd-history__item">
      <span className={`sd-history__icon sd-history__icon--${look.tone}`} aria-hidden="true">
        <i className={`bi bi-${look.icon}`} />
      </span>
      <div className="sd-history__body">
        <p className="sd-history__line">
          <strong>{event.label}</strong>
          <span className="sd-history__who"> · {whoDidIt(event)}</span>
        </p>
        <p className="sd-history__deal">
          <Link to={`/transactions/${event.deal.reference}`}>{event.deal.title}</Link>
          <span className="sd-deal-ref">{event.deal.reference}</span>
          <span className="sd-figure">{formatKES(event.deal.amount)}</span>
        </p>
        {event.note && <p className="sd-history__note">{event.note}</p>}
      </div>
      <div className="sd-history__side">
        <time dateTime={event.created_at}>{TIME.format(new Date(event.created_at))}</time>
        {event.to_status && <StatusBadge status={event.to_status} />}
      </div>
    </li>
  )
}

export default function HistoryPage() {
  usePageTitle('History')
  const { user } = useAuth()
  const list = usePagedList((page) => fetchActivity(page), [])

  const now = Date.now()
  const today = DAY_KEY.format(new Date(now))
  const yesterday = DAY_KEY.format(new Date(now - 86400000))

  return (
    <>
      <div className="sd-page-header">
        <div>
          <h1>History</h1>
          <p>Everything that happened on your transactions, newest first. This record cannot be edited.</p>
        </div>
      </div>

      <FormAlert>{list.error}</FormAlert>

      {list.items === null && !list.error && (
        <LoadingRegion label="Loading your history…">
          <div className="sd-card p-4"><SkeletonText lines={6} /></div>
        </LoadingRegion>
      )}

      {list.items?.length === 0 && (
        <EmptyState
          icon="clock-history"
          title="Nothing here yet"
          className="sd-card"
          action={user?.role !== 'agent'
            ? <Link to="/transactions/new" className="btn btn-primary">Create a transaction</Link>
            : null}
        >
          When you create, accept or cancel a deal, each step is recorded here with the date and time.
        </EmptyState>
      )}

      {list.items?.length > 0 && (
        <>
          {groupByDay(list.items).map((group) => (
            <section key={group.key} className="sd-history" aria-labelledby={`day-${group.key}`}>
              <h2 id={`day-${group.key}`} className="sd-history__day">
                {dayHeading(group.key, today, yesterday, group.sample)}
              </h2>
              <ol className="sd-card sd-history__list">
                {group.events.map((event) => <Entry key={event.id} event={event} />)}
              </ol>
            </section>
          ))}
          {list.hasMore && (
            <div className="text-center mt-3">
              <button type="button" className="btn btn-outline-primary" onClick={list.loadMore} disabled={list.loadingMore}>
                {list.loadingMore ? 'Loading…' : 'Show older'}
              </button>
            </div>
          )}
        </>
      )}
    </>
  )
}
