/**
 * Display information for each transaction status.
 * The keys mirror the Django transaction state machine (apps/transactions).
 * `tone` picks the badge colour (see components/ui/ui.css):
 *   green = money secured or deal finished, cocoa = goods on the move,
 *   amber = waiting on someone, red = disputed, neutral = closed without a sale.
 * The backend alone decides the status itself.
 */
export const TRANSACTION_STATUS = {
  pending_acceptance: { label: 'Pending acceptance', tone: 'amber', icon: 'hourglass-split' },
  awaiting_payment: { label: 'Awaiting payment', tone: 'amber', icon: 'wallet2' },
  payment_secured: { label: 'Payment secured', tone: 'green', icon: 'shield-lock' },
  awaiting_dispatch: { label: 'Awaiting dispatch', tone: 'amber', icon: 'box-seam' },
  shipped: { label: 'Shipped', tone: 'cocoa', icon: 'truck' },
  delivered: { label: 'Delivered', tone: 'cocoa', icon: 'house-check' },
  awaiting_confirmation: { label: 'Awaiting confirmation', tone: 'amber', icon: 'clipboard-check' },
  release_pending: { label: 'Release pending', tone: 'amber', icon: 'hourglass-split' },
  completed: { label: 'Completed', tone: 'green', icon: 'check-circle' },
  disputed: { label: 'Disputed', tone: 'red', icon: 'exclamation-octagon' },
  cancelled: { label: 'Cancelled', tone: 'neutral', icon: 'x-circle' },
  refund_pending: { label: 'Refund pending', tone: 'amber', icon: 'arrow-counterclockwise' },
  refunded: { label: 'Refunded', tone: 'neutral', icon: 'arrow-return-left' },
}
