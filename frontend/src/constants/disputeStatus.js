/**
 * Display information for each dispute status (keys mirror
 * apps/disputes/models.py DisputeStatus). Tones match the StatusBadge colours.
 */
export const DISPUTE_STATUS = {
  open: { label: 'Open', tone: 'red', icon: 'exclamation-octagon' },
  under_review: { label: 'Under review', tone: 'amber', icon: 'search' },
  resolved_refund: { label: 'Resolved: refunded', tone: 'neutral', icon: 'arrow-return-left' },
  resolved_release: { label: 'Resolved: paid to seller', tone: 'green', icon: 'check-circle' },
}
