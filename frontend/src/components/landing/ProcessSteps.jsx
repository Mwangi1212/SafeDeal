import Reveal from '../ui/Reveal.jsx'

/**
 * The four-step SafeDeal process. Shared by the landing page (compact) and
 * the How It Works page (with details).
 */
export const PROCESS_STEPS = [
  {
    icon: 'file-earmark-text',
    title: 'Create a transaction',
    text: 'The buyer, the seller or an agent enters what is being sold, the price and the terms, then shares an invitation link.',
    details: [
      'Item description, price and dispatch deadline',
      'The other side reviews and accepts or declines the terms',
      'Every deal gets a unique reference number',
    ],
  },
  {
    icon: 'shield-lock',
    title: 'Secure the payment',
    text: 'The buyer pays by M-Pesa. SafeDeal holds the money: the seller can see it is there, but cannot touch it yet.',
    details: [
      'The payment is confirmed by M-Pesa before the seller ships',
      'The seller knows the buyer is serious',
      'Nobody can release funds from the browser alone',
    ],
  },
  {
    icon: 'truck',
    title: 'Confirm delivery',
    text: 'The seller dispatches the goods and records the courier and tracking number. The buyer inspects what arrives.',
    details: [
      'Courier name, tracking number and a note for the buyer',
      'A fair, fixed inspection window for the buyer',
      'Problems can be raised as a dispute',
    ],
  },
  {
    icon: 'cash-coin',
    title: 'Release payment',
    text: 'Once the buyer confirms receipt, or the inspection window closes without a dispute, the money is released to the seller\'s SafeDeal wallet, ready to withdraw to M-Pesa.',
    details: [
      'No indefinite delays from either side',
      'Disputed deals are paused until reviewed',
      'M-Pesa receipt numbers and the full history for both sides',
    ],
  },
]

export default function ProcessSteps({ detailed = false }) {
  return (
    <ol className={`sd-steps ${detailed ? 'sd-steps--detailed' : ''}`}>
      {PROCESS_STEPS.map((step, index) => (
        <Reveal as="li" key={step.title} className="sd-step" delay={index}>
          <div className="sd-step-marker">
            <span className="sd-step-icon"><i className={`bi bi-${step.icon}`} aria-hidden="true" /></span>
            <span className="sd-step-number">Step {index + 1}</span>
          </div>
          <h3 className="sd-step-title">{step.title}</h3>
          <p className="sd-step-text">{step.text}</p>
          {detailed && (
            <ul className="sd-step-details">
              {step.details.map((d) => (
                <li key={d}><i className="bi bi-check2" aria-hidden="true" />{d}</li>
              ))}
            </ul>
          )}
        </Reveal>
      ))}
    </ol>
  )
}
