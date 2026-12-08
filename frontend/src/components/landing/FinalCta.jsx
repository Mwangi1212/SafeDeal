import { Link } from 'react-router-dom'

import Reveal from '../ui/Reveal.jsx'

/** Closing espresso call-to-action band, reused at the bottom of public pages. */
export default function FinalCta({
  title = 'Make Your Next Online Deal a Safer One.',
  text = 'Create a free account and start your first protected transaction in minutes.',
  to = '/register',
  cta = 'Get Started',
}) {
  return (
    <section className="sd-final-cta" aria-labelledby="final-cta-title">
      <div className="container">
        <Reveal className="sd-final-cta-inner">
          <div>
            <h2 id="final-cta-title">{title}</h2>
            <p>{text}</p>
          </div>
          <Link to={to} className="btn btn-primary btn-lg sd-btn-animated">
            {cta} <i className="bi bi-arrow-right ms-1 sd-btn-arrow" aria-hidden="true" />
          </Link>
        </Reveal>
      </div>
    </section>
  )
}
