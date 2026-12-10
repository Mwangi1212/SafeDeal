/**
 * Content for the Buyers / Sellers / Agents navbar dropdowns AND their pages
 * (/buyers, /sellers, /agents). One source, so the menu and the pages always
 * match. Each service's `id` is the section anchor on the role page.
 *
 * Wording rule: describe only what SafeDeal actually does. No fee amounts,
 * commissions, licences or statistics that aren't in the product.
 */
export const ROLE_NAV = [
  {
    key: 'buyers',
    role: 'buyer',
    label: 'Buyers',
    path: '/buyers',
    icon: 'bag-check',
    eyebrow: 'For buyers',
    title: 'Buy online without the fear of being scammed',
    intro:
      'Your payment is held safely until you confirm the item or service is what you agreed. The seller is paid only then.',
    services: [
      {
        id: 'pay-safely',
        icon: 'shield-lock',
        title: 'Pay safely through escrow',
        summary: 'Your money is held until you confirm delivery',
        body: 'You pay into the deal, not to the seller. The seller sees that the money is secured, ships with confidence, and is paid only after you confirm.',
      },
      {
        id: 'track',
        icon: 'geo-alt',
        title: 'Track every step',
        summary: 'One shared timeline with the seller',
        body: 'Agreed terms, payment, dispatch and delivery all appear on one timeline that you and the seller both see, with the time of every step.',
      },
      {
        id: 'inspect',
        icon: 'search',
        title: 'Inspect before release',
        summary: 'Check the item before the seller is paid',
        body: 'When the item arrives you have an inspection window to check it matches what was agreed, before any money moves to the seller.',
      },
      {
        id: 'disputes',
        icon: 'exclamation-octagon',
        title: 'Raise a dispute',
        summary: 'Funds stay held while it is reviewed',
        body: 'If something is wrong, open a dispute. The money stays held while both sides explain what happened and SafeDeal reviews the case against the published dispute policy.',
      },
    ],
    trust: 'The seller is paid only after you confirm, or after your inspection time ends without a complaint',
    cta: 'Sign up as a buyer',
  },
  {
    key: 'sellers',
    role: 'seller',
    label: 'Sellers',
    path: '/sellers',
    icon: 'shop',
    eyebrow: 'For sellers',
    title: 'Sell to strangers with proof the money is there',
    intro:
      'See that the buyer has paid before you ship, record proof of dispatch and delivery, and get paid when the deal is done.',
    services: [
      {
        id: 'get-paid',
        icon: 'cash-coin',
        title: 'Get paid with confidence',
        summary: "The buyer's payment is secured before you ship",
        body: 'The buyer pays into the deal first. You can see the payment is secured before you send anything, so there are no fake payment screenshots to worry about.',
      },
      {
        id: 'deal-link',
        icon: 'link-45deg',
        title: 'Share a deal link',
        summary: 'Send your terms to a buyer in one link',
        body: 'Set the item, price and deadlines once, then send the buyer a link. They review and accept the same terms you agreed in chat.',
      },
      {
        id: 'proof',
        icon: 'truck',
        title: 'Record dispatch and delivery',
        summary: 'Details recorded on the deal',
        body: 'Add the courier and tracking number, or record an in-person handover. The details stay on the deal timeline for both sides to see.',
      },
      {
        id: 'fair-rules',
        icon: 'clipboard2-check',
        title: 'Fair dispute rules',
        summary: 'Decisions based on recorded evidence',
        body: 'Disputes are decided on the evidence recorded during the deal, not on who shouts loudest. Buyers have deadlines too, so a deal cannot stall forever.',
      },
    ],
    trust: 'You see that the payment is secured before you send anything',
    cta: 'Sign up as a seller',
  },
  {
    key: 'agents',
    role: 'agent',
    label: 'Agents',
    path: '/agents',
    icon: 'people',
    eyebrow: 'For agents',
    title: 'Broker deals that both sides can trust',
    intro:
      'Set up a deal between a buyer and a seller you know, and follow it from agreement to completion on one dashboard.',
    services: [
      {
        id: 'set-up-deals',
        icon: 'diagram-3',
        title: 'Set up deals between buyers and sellers',
        summary: 'You create the deal, both parties accept',
        body: 'Enter the terms once. The buyer and the seller each review and accept them, so nobody can later claim different terms were agreed.',
      },
      {
        id: 'two-links',
        icon: 'link-45deg',
        title: 'One link for each side',
        summary: 'Buyer and seller accept the same terms',
        body: 'You get two invitation links: one for the buyer and one for the seller. The deal starts only when both have accepted, and the buyer then pays SafeDeal by M-Pesa.',
      },
      {
        id: 'track-deals',
        icon: 'kanban',
        title: 'Track every deal you broker',
        summary: 'All your deals on one dashboard',
        body: 'See the status of each deal you arranged, what is waiting on whom, and the full history if a question comes up later.',
      },
    ],
    trust: 'The money is held by SafeDeal, not by you or either party, until the deal is done',
    cta: 'Sign up as an agent',
  },
]

export const roleNavByKey = (key) => ROLE_NAV.find((r) => r.key === key)
