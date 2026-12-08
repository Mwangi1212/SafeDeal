import Reveal from './Reveal.jsx'
import './ui.css'

/** Eyebrow + heading + supporting text, used at the top of page sections. */
export default function SectionHeader({ eyebrow, title, children, align = 'center', as: Heading = 'h2', id }) {
  return (
    <Reveal as="header" className={`sd-section-header sd-section-header--${align}`}>
      {eyebrow && <span className="sd-eyebrow">{eyebrow}</span>}
      <Heading id={id} className="sd-section-title">{title}</Heading>
      {children && <p className="sd-lead mb-0">{children}</p>}
    </Reveal>
  )
}
