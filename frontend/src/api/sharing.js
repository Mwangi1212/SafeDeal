import api from './client.js'

/**
 * Personal links (apps/transactions/sharing.py). A seller or agent shares
 * /pay/<code>; a buyer who opens it can start a protected deal with them.
 */

/** My link: { url, code, profile }. Sellers and agents only. */
export const fetchMyShareLink = () => api.get('/share/me/').then((r) => r.data)

/** Public: whose link this is, { profile, blocked_reason? }. Works signed out. */
export const fetchShareLink = (code) => api.get(`/share/${code}/`).then((r) => r.data)

/** A buyer starts a deal from the link. Returns the deal. */
export const startDealFromLink = (code, terms) => api.post(`/share/${code}/deals/`, terms).then((r) => r.data)
