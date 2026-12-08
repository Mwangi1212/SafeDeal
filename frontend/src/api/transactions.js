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

export const acceptInvitation = (token) => api.post(`/transactions/invite/${token}/accept/`).then((r) => r.data)

export const declineInvitation = (token, reason) =>
  api.post(`/transactions/invite/${token}/decline/`, { reason }).then((r) => r.data)
export const fetchSummary = () => api.get('/transactions/summary/').then((r) => r.data)
