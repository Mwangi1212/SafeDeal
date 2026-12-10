/**
 * Terms of Service, Privacy Policy and Dispute Policy (pages/LegalPage.jsx).
 *
 * Every rule here matches what the code enforces (apps/transactions,
 * apps/payments, apps/disputes and config/settings.py). If a setting such as
 * a deadline or the fee changes, change the wording here too.
 *
 * These are plain-language descriptions of how SafeDeal works. Have them
 * reviewed by a Kenyan advocate before SafeDeal handles real money.
 */

export const LEGAL_UPDATED = '10 December 2026'

export const LEGAL_DOCS = {
  terms: {
    title: 'Terms of Service',
    intro: 'These terms explain what SafeDeal does, what it does not do, and the rules every buyer, seller and agent agrees to when using it.',
    sections: [
      {
        heading: 'What SafeDeal is',
        body: [
          'SafeDeal holds a buyer\'s payment while a deal is completed, and releases it to the seller once the buyer confirms the item is as agreed, or the buyer\'s inspection time ends without a dispute.',
          'SafeDeal is not a marketplace. We do not list, sell, inspect or deliver goods, and we do not set prices. Buyers and sellers find each other elsewhere and agree their own terms.',
        ],
      },
      {
        heading: 'Your account',
        body: [
          'You need an account with a valid email address and a phone number. You choose one role when you sign up: buyer, seller or agent. Your role can only be changed by SafeDeal staff on request.',
          'Every sign-in with a password needs a 6-digit code sent to your email. If you continue with Google, Google confirms who you are instead.',
          'Keep your password and email account secure. You are responsible for what is done with your account.',
        ],
      },
      {
        heading: 'Creating and accepting a deal',
        body: [
          'A buyer, a seller or an agent creates a deal with the item, description, price and how many days the seller has to dispatch (1 to 14 days). A buyer also gives the seller\'s name and email address, and SafeDeal emails the seller the invitation. The price must be between KES 100 and KES 1,000,000, in whole shillings.',
          'The deal is shared with a private invitation link. An agent\'s deal has two links, one for the buyer and one for the seller. The other side has 72 hours to accept or decline.',
          'Once everyone has accepted, the terms are fixed. To change them, cancel the deal and create a new one.',
        ],
      },
      {
        heading: 'Paying, delivery and release',
        list: [
          'After acceptance, the buyer has 48 hours to pay the total shown on the deal by M-Pesa. If they do not, the deal is cancelled.',
          'The money is held by SafeDeal. The seller can see that it is secured but cannot receive it yet.',
          'The seller must dispatch within the agreed number of days and record how it was sent. If they do not, the buyer is refunded in full automatically. The seller may also choose to refund the buyer before dispatching.',
          'After delivery, the buyer has 48 hours to inspect the item and either confirm or open a dispute. If they do neither, the payment is released to the seller.',
          'When the buyer confirms, or the inspection time ends, the payment is released: the seller\'s SafeDeal wallet is credited with the full price. The deal is completed once the release is confirmed.',
        ],
      },
      {
        heading: 'Your wallet',
        list: [
          'Your wallet shows your available balance, protected funds, pending releases and refunds, fees and the full history of your money on SafeDeal. Every figure is calculated from SafeDeal\'s ledger of money movements.',
          'Protected funds (a buyer\'s payment held on a deal) and pending releases or refunds are not available money: they can\'t be withdrawn, transferred or spent.',
          'You can deposit money into your wallet from M-Pesa. A deposit is added to your available balance once M-Pesa confirms it, and you can use it to pay for a deal or withdraw it.',
          'You can withdraw your available balance to the M-Pesa number on your own account only. A withdrawal that M-Pesa can\'t complete is returned to your available balance.',
        ],
      },
      {
        heading: 'Fees',
        body: [
          'SafeDeal charges the buyer a small percentage of the price (currently 0.5%), rounded to whole shillings and shown on the deal before anyone accepts it. The seller is never charged the fee.',
          'If a deal is refunded, the buyer gets back everything they paid, including the fee.',
        ],
      },
      {
        heading: 'Cancelling',
        body: [
          'Before the deal is accepted, only the person who created it can cancel it. After acceptance and before payment, anyone on the deal can cancel it. Once the payment is secured, a deal can no longer be cancelled: problems are handled through a dispute.',
        ],
      },
      {
        heading: 'Things you must not do',
        list: [
          'Use SafeDeal for anything illegal, including stolen, counterfeit or prohibited goods.',
          'Give false information about yourself or about an item.',
          'Ask the other side to pay or deliver outside SafeDeal once a deal has been created on it.',
          'Try to access accounts, deals or data that are not yours.',
        ],
      },
      {
        heading: 'Limits of our responsibility',
        body: [
          'SafeDeal checks that payments and payouts follow the rules above. We do not check the quality, legality or condition of items, and we are not a party to the agreement between buyer and seller.',
          'M-Pesa payments depend on Safaricom\'s services. If M-Pesa is unavailable, payments and payouts may be delayed until it is available again.',
          'SafeDeal is in development and currently uses M-Pesa\'s test system, so no real money is collected or paid out.',
        ],
      },
    ],
  },

  privacy: {
    title: 'Privacy Policy',
    intro: 'This policy explains what information SafeDeal keeps about you, why, and who else sees it.',
    sections: [
      {
        heading: 'What we collect',
        list: [
          'Account details: your name, email address, phone number, role and password (stored only as a secure hash, never in readable form).',
          'If you continue with Google: your Google account\'s ID, name and verified email address. We never receive your Google password.',
          'Deals: the terms you enter, invitation responses, delivery details such as the courier and tracking number, and the timeline of everything that happened.',
          'Payments: the M-Pesa phone number used, amounts, M-Pesa receipt numbers and the result Safaricom reports.',
          'Disputes and notifications: the messages you write in a dispute and the notifications we show you.',
          'Security records: one-time sign-in codes (stored as hashes), and when you last signed in.',
        ],
      },
      {
        heading: 'Why we use it',
        list: [
          'To run your account and sign you in securely.',
          'To run each deal: show the terms, deadlines and timeline, take payments and send payouts.',
          'To decide disputes fairly, based on what was recorded during the deal.',
          'To prevent fraud and misuse of SafeDeal.',
        ],
      },
      {
        heading: 'What other people on a deal see',
        body: [
          'The buyer, seller and agent on a deal see each other\'s names, the terms and the timeline. They do not see each other\'s email address or full phone number. Payment records show phone numbers partly hidden (for example 0712 *** 678).',
        ],
      },
      {
        heading: 'Who else receives information',
        list: [
          'Safaricom, to process M-Pesa payments and payouts: the phone number and amount.',
          'Google, if you choose to continue with Google, and because its Gmail service sends SafeDeal\'s emails (such as sign-in codes).',
          'Our hosting provider, which stores SafeDeal\'s database and runs the website.',
        ],
        body: ['We do not sell your information and we do not use it for advertising.'],
      },
      {
        heading: 'Cookies',
        body: [
          'SafeDeal uses two cookies: one that keeps you signed in (it expires after 12 hours) and one that protects forms against forged requests. We do not use advertising or tracking cookies.',
        ],
      },
      {
        heading: 'How long we keep it',
        body: [
          'Deal, payment and dispute records are kept after a deal ends, because they are the record of what happened with money. Account details are kept while your account exists.',
        ],
      },
      {
        heading: 'Your rights',
        body: [
          'Under Kenya\'s Data Protection Act, 2019, you can ask to see the personal data we hold about you, to correct it, or to have it deleted where we are not required to keep it. You can update your name and phone number yourself on your profile page. For anything else, contact us using the details on the Contact page.',
        ],
      },
    ],
  },

  'dispute-policy': {
    title: 'Dispute Policy',
    intro: 'If something goes wrong with a paid deal, a dispute freezes the money and lets SafeDeal decide, based on what was recorded.',
    sections: [
      {
        heading: 'When you can open a dispute',
        body: [
          'The buyer or the seller can open a dispute from the moment the payment is secured until the deal is completed. Before payment, there is nothing to dispute: the deal can simply be cancelled.',
          'A buyer who receives an item that is not as agreed must open the dispute before their 48-hour inspection time ends. After that, the payment is released to the seller.',
          'Only one dispute can be opened per deal.',
        ],
      },
      {
        heading: 'What you can report',
        list: [
          'Item not received',
          'Item not as described',
          'Item arrived damaged',
          'Wrong item sent',
          'The other person stopped responding',
          'Something else',
        ],
        body: ['You describe what happened (at least a few sentences) and say what outcome you are asking for.'],
      },
      {
        heading: 'What happens next',
        list: [
          'The deal is frozen: no deadline moves it on and no money is released while the dispute is open.',
          'The other side is notified and both sides can add messages to the dispute thread. Keep all communication about the deal there.',
          'A SafeDeal reviewer looks at the deal\'s terms, the timeline, the delivery details and the messages.',
        ],
      },
      {
        heading: 'The decision',
        body: [
          'SafeDeal decides either to refund the buyer in full, or to release the payment to the seller. The decision and the reason are shown to both sides in the dispute thread, and the money is then added to the buyer\'s or the seller\'s SafeDeal wallet.',
          'Decisions are based on what was agreed and recorded on SafeDeal. Agreements made outside SafeDeal that are not in the deal\'s description cannot be checked.',
        ],
      },
      {
        heading: 'How to make your case',
        list: [
          'Write a clear description when you create a deal: it is what a dispute is judged against.',
          'Sellers: record the courier and tracking number when you dispatch.',
          'Buyers: check the item as soon as it arrives, and open a dispute within the inspection time if something is wrong.',
          'Answer messages in the dispute thread promptly.',
        ],
      },
    ],
  },
}
