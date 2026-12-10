import api from './client.js'

/**
 * Wallet (apps/wallet). Every figure is calculated by the server from the
 * ledger; the page can only display them and ask for a withdrawal.
 */

export const fetchWallet = () => api.get('/wallet/').then((r) => r.data)

/** Ledger history, newest first. A DRF page. */
export const fetchWalletHistory = (page = 1) => api.get('/wallet/history/', { params: { page } }).then((r) => r.data)

/** Add money to my wallet: sends an M-Pesa prompt. Returns the payment (poll it with fetchPayment). */
export const deposit = (amount, phoneNumber) =>
  api.post('/wallet/deposit/', { amount, phone_number: phoneNumber }).then((r) => r.data)

/** Withdraw available money to my own M-Pesa number. Returns { withdrawal, wallet }. */
export const withdraw = (amount) => api.post('/wallet/withdraw/', { amount }).then((r) => r.data)
