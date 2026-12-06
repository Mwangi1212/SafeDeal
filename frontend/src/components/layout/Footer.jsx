import { Link } from 'react-router-dom'

import Logo from '../brand/Logo.jsx'
import './layout.css'

const COLUMNS = [
  {
    title: 'Product',
    links: [
      { to: '/how-it-works', label: 'How It Works' },
      { to: '/register', label: 'Start a Transaction' },
      { to: '/login', label: 'Log in' },
    ],
  },
  {
    title: 'Company',
    links: [
      { to: '/about', label: 'About SafeDeal' },
      { to: '/contact', label: 'Contact' },
    ],
  },
  {
    title: 'Legal',
    // Placeholder routes until the legal documents are written.
    links: [
      { to: '/terms', label: 'Terms of Service' },
      { to: '/privacy', label: 'Privacy Policy' },
      { to: '/dispute-policy', label: 'Dispute Policy' },
    ],
  },
]

export default function Footer() {
  const year = new Date().getFullYear()

  return (
    <footer className="sd-footer">
      <div className="container">
        <div className="row g-4 g-lg-5">
          <div className="col-lg-4">
            <Logo variant="light" />
            <p className="sd-footer-tagline">Your Money Is Safe Until Your Deal Is Done.</p>
            <ul className="sd-footer-contact list-unstyled">
              <li><i className="bi bi-envelope" aria-hidden="true" /> support@safedeal.example</li>
              <li><i className="bi bi-telephone" aria-hidden="true" /> +254 700 000 000</li>
              <li><i className="bi bi-geo-alt" aria-hidden="true" /> Nairobi, Kenya</li>
            </ul>
          </div>

          {COLUMNS.map((col) => (
            <div key={col.title} className="col-6 col-md-4 col-lg-2 offset-lg-0">
              <h2 className="sd-footer-heading">{col.title}</h2>
              <ul className="list-unstyled sd-footer-links">
                {col.links.map((link) => (
                  <li key={link.to}><Link to={link.to}>{link.label}</Link></li>
                ))}
              </ul>
            </div>
          ))}
        </div>

        <div className="sd-footer-bottom">
          <span>© {year} SafeDeal. All rights reserved.</span>
          <span className="sd-footer-notice">
            <i className="bi bi-info-circle" aria-hidden="true" /> SafeDeal is in development.
            Payments are simulated and no real funds are held.
          </span>
        </div>
      </div>
    </footer>
  )
}
