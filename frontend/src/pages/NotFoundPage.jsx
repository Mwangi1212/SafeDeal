import { Link } from 'react-router-dom'

import usePageTitle from '../hooks/usePageTitle.js'

export default function NotFoundPage() {
  usePageTitle('Page not found')

  return (
    <section className="sd-section">
      <div className="container text-center" style={{ maxWidth: 560 }}>
        <p className="sd-eyebrow justify-content-center">Error 404</p>
        <h1 className="h2">Page not found</h1>
        <p className="sd-lead">The page you are looking for does not exist or has moved.</p>
        <Link to="/" className="btn btn-primary mt-2">Back to home</Link>
      </div>
    </section>
  )
}
