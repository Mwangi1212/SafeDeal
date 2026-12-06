import { Link } from 'react-router-dom'

import usePageTitle from '../hooks/usePageTitle.js'
import './landing.css'

/** Holding page for routes whose real page is built in a later phase. */
export default function PlaceholderPage({ title, message = 'This page is being built and will be available soon.' }) {
  usePageTitle(title)

  return (
    <section className="sd-section">
      <div className="container text-center" style={{ maxWidth: 560 }}>
        <span className="sd-icon-tile mb-3"><i className="bi bi-tools" aria-hidden="true" /></span>
        <h1 className="h2">{title}</h1>
        <p className="sd-lead">{message}</p>
        <Link to="/" className="btn btn-primary mt-2">Back to home</Link>
      </div>
    </section>
  )
}
