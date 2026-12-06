import { Link } from 'react-router-dom'

/** Closing navy call-to-action band, reused at the bottom of public pages. */
export default function FinalCta({
  title = 'Make Your Next Online Deal a Safer One.',
  text = 'Create a free account and start your first protected transaction in minutes.',
}) {
  return (
    <section className="sd-final-cta" aria-labelledby="final-cta-title">
      <div className="container">
        <div className="sd-final-cta-inner">
          <div>
            <h2 id="final-cta-title">{title}</h2>
            <p>{text}</p>
          </div>
          <Link to="/register" className="btn btn-primary btn-lg">
            Get Started <i className="bi bi-arrow-right ms-1" aria-hidden="true" />
          </Link>
        </div>
      </div>
    </section>
  )
}
