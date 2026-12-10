import api from './client.js'

/**
 * M-Pesa payments (apps/payments). The buyer starts a payment, the server
 * sends the M-Pesa PIN prompt to their phone, and the page asks for the
 * payment's status every few seconds until M-Pesa answers.
 */

/** Send the M-Pesa prompt for a deal. Returns the payment (status "pending"). */
export const startPayment = (reference, phoneNumber) =>
  api.post(`/transactions/${reference}/pay/`, { phone_number: phoneNumber }).then((r) => r.data)

/** The payment's current status: pending, success, failed or cancelled. */
export const fetchPayment = (id) => api.get(`/payments/${id}/`).then((r) => r.data)

/** Pay the deal's total from my available wallet balance. Returns the deal. */
export const payFromWallet = (reference) =>
  api.post(`/transactions/${reference}/pay-from-wallet/`).then((r) => r.data)

/**
 * Test mode only: stand in for the person approving or declining on their phone.
 * Returns the deal, or for a wallet deposit { payment, wallet }.
 */
export const simulatePayment = (id, approve) =>
  api.post(`/payments/${id}/simulate/`, { approve }).then((r) => r.data)
