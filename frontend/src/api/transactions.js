import api from './client.js'

/** Deal (transaction) API calls. The server decides every rule and status. */

export const fetchRules = () => api.get('/transactions/rules/').then((r) => r.data)

/** status: 'open' | 'closed' | undefined (all). Returns a DRF page: { count, results, next, previous }. */
export const fetchDeals = (status, page = 1) =>
  api.get('/transactions/', { params: { status, page } }).then((r) => r.data)

export const createDeal = (deal) => api.post('/transactions/', deal).then((r) => r.data)

export const fetchDeal = (reference) => api.get(`/transactions/${reference}/`).then((r) => r.data)

export const cancelDeal = (reference, reason) =>
  api.post(`/transactions/${reference}/cancel/`, { reason }).then((r) => r.data)

export const fetchInvitation = (token) => api.get(`/transactions/invite/${token}/`).then((r) => r.data)

/** Public (no sign-in): who sent this invitation and for what, so a seller who got it by email knows what they're joining. */
export const fetchInvitationPreview = (token) => api.get(`/transactions/invite/${token}/preview/`).then((r) => r.data)

export const acceptInvitation = (token) => api.post(`/transactions/invite/${token}/accept/`).then((r) => r.data)

export const declineInvitation = (token, reason) =>
  api.post(`/transactions/invite/${token}/decline/`, { reason }).then((r) => r.data)
export const fetchSummary = () => api.get('/transactions/summary/').then((r) => r.data)

/** History: timeline events across all my deals, newest first. A DRF page. */
export const fetchActivity = (page = 1) => api.get('/transactions/activity/', { params: { page } }).then((r) => r.data)

/** Seller: the item is on its way. { method, courier, tracking_number, note } */
export const markDispatched = (reference, shipment) =>
  api.post(`/transactions/${reference}/dispatch/`, shipment).then((r) => r.data)

/** Buyer or seller: the item arrived (starts the buyer's inspection time). */
export const markDelivered = (reference) => api.post(`/transactions/${reference}/delivered/`).then((r) => r.data)

/** Buyer: everything is as agreed, release the payment to the seller. */
export const confirmReceipt = (reference) => api.post(`/transactions/${reference}/confirm/`).then((r) => r.data)

/** Seller: can't deliver after all, refund the buyer. */
export const refundBuyer = (reference, reason) =>
  api.post(`/transactions/${reference}/refund/`, { reason }).then((r) => r.data)
