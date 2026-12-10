import api from './client.js'

/** Dispute API calls. The server decides who may open, write and see what. */

export const fetchDisputeOptions = () => api.get('/disputes/options/').then((r) => r.data)

/** status: 'active' | 'resolved' | undefined (all). Returns a DRF page. */
export const fetchDisputes = (status, page = 1) =>
  api.get('/disputes/', { params: { status, page } }).then((r) => r.data)

export const fetchDispute = (reference) => api.get(`/disputes/${reference}/`).then((r) => r.data)

export const openDispute = (data) => api.post('/disputes/', data).then((r) => r.data)

export const sendDisputeMessage = (reference, body) =>
  api.post(`/disputes/${reference}/messages/`, { body }).then((r) => r.data)
