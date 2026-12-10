import api from './client.js'

/** In-app notifications. */

export const fetchNotifications = (unreadOnly = false, page = 1) =>
  api.get('/notifications/', { params: { page, unread: unreadOnly ? 1 : undefined } }).then((r) => r.data)

export const fetchUnreadCount = () => api.get('/notifications/unread-count/').then((r) => r.data.unread)

export const markNotificationRead = (id) => api.post(`/notifications/${id}/read/`).then((r) => r.data.unread)

export const markAllNotificationsRead = () => api.post('/notifications/read-all/').then((r) => r.data.unread)

/** Tell the sidebar badge to refresh after the count changes. */
export const NOTIFICATIONS_CHANGED = 'sd:notifications-changed'
export const announceNotificationsChanged = () => window.dispatchEvent(new Event(NOTIFICATIONS_CHANGED))
