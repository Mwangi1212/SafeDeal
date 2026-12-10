import { useState } from 'react'
import { useNavigate } from 'react-router-dom'

import { parseApiError } from '../../api/errors.js'
import {
  announceNotificationsChanged,
  fetchNotifications,
  markAllNotificationsRead,
  markNotificationRead,
} from '../../api/notifications.js'
import FormAlert from '../../components/forms/FormAlert.jsx'
import EmptyState from '../../components/ui/EmptyState.jsx'
import { LoadingRegion, SkeletonText } from '../../components/ui/Skeleton.jsx'
import { useToast } from '../../context/ToastContext.jsx'
import usePagedList from '../../hooks/usePagedList.js'
import usePageTitle from '../../hooks/usePageTitle.js'
import { formatDateTime, timeAgo } from '../../utils/format.js'
import '../../components/dashboard/dashboard.css'
import '../../components/transactions/transactions.css'
import './activity.css'

const KIND_ICON = {
  deal: 'arrow-left-right',
  dispute: 'exclamation-octagon',
  wallet: 'wallet2',
  account: 'person-circle',
}

const TABS = [
  { key: false, label: 'All' },
  { key: true, label: 'Unread' },
]

function NotificationItem({ item, onOpen }) {
  return (
    <li>
      <button type="button" className={`sd-card sd-notice ${item.is_read ? '' : 'is-unread'}`} onClick={() => onOpen(item)}>
        <span className={`sd-notice__icon sd-notice__icon--${item.kind}`} aria-hidden="true">
          <i className={`bi bi-${KIND_ICON[item.kind] ?? 'bell'}`} />
        </span>
        <span className="sd-notice__body">
          <span className="sd-notice__title">
            {!item.is_read && <span className="visually-hidden">Unread: </span>}
            {item.title}
          </span>
          {item.body && <span className="sd-notice__text">{item.body}</span>}
          <span className="sd-notice__meta">
            {item.kind_label} · <time dateTime={item.created_at} title={formatDateTime(item.created_at)}>{timeAgo(item.created_at)}</time>
          </span>
        </span>
        {!item.is_read && <span className="sd-notice__dot" aria-hidden="true" />}
      </button>
    </li>
  )
}

export default function NotificationsPage() {
  usePageTitle('Notifications')
  const navigate = useNavigate()
  const toast = useToast()
  const [unreadOnly, setUnreadOnly] = useState(false)
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState('')
  const list = usePagedList((page) => fetchNotifications(unreadOnly, page), [unreadOnly])

  const open = async (item) => {
    if (!item.is_read) {
      list.setItems((items) => items.map((n) => (n.id === item.id ? { ...n, is_read: true } : n)))
      try {
        await markNotificationRead(item.id)
        announceNotificationsChanged()
      } catch {
        // Not worth stopping the user for: the item just stays unread on the server.
      }
    }
    if (item.link) navigate(item.link)
  }

  const markAll = async () => {
    setBusy(true)
    setActionError('')
    try {
      await markAllNotificationsRead()
      announceNotificationsChanged()
      if (unreadOnly) list.reload()
      else list.setItems((items) => items.map((n) => ({ ...n, is_read: true })))
      toast.success('All notifications marked as read.')
    } catch (err) {
      setActionError(parseApiError(err).formError)
    } finally {
      setBusy(false)
    }
  }

  const hasUnread = list.items?.some((n) => !n.is_read)

  return (
    <>
      <div className="sd-page-header">
        <div>
          <h1>Notifications</h1>
          <p>Updates on your transactions, payments and disputes.</p>
        </div>
        <button type="button" className="btn btn-outline-primary" onClick={markAll} disabled={busy || !hasUnread}>
          <i className="bi bi-check2-all me-1" aria-hidden="true" /> Mark all as read
        </button>
      </div>

      <div className="sd-deal-tabs" role="tablist" aria-label="Filter notifications">
        {TABS.map((t) => (
          <button key={t.label} type="button" role="tab" aria-selected={unreadOnly === t.key} onClick={() => setUnreadOnly(t.key)}>
            {t.label}
          </button>
        ))}
      </div>

      <FormAlert>{list.error || actionError}</FormAlert>

      {list.items === null && !list.error && (
        <LoadingRegion label="Loading your notifications…">
          {[0, 1, 2].map((i) => <div key={i} className="sd-card p-3 mb-2"><SkeletonText lines={2} /></div>)}
        </LoadingRegion>
      )}

      {list.items?.length === 0 && (
        <EmptyState icon="bell" title={unreadOnly ? "You're all caught up" : 'No notifications yet'} className="sd-card">
          {unreadOnly
            ? 'You have read every notification.'
            : 'When someone accepts your deal, a payment arrives or a dispute is opened, you will see it here.'}
        </EmptyState>
      )}

      {list.items?.length > 0 && (
        <>
          <ul className="sd-notice-list">
            {list.items.map((item) => <NotificationItem key={item.id} item={item} onOpen={open} />)}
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
    </>
  )
}
