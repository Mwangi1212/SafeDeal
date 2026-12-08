import useInView from '../../hooks/useInView.js'

import './ui.css'

/**
 * Fades and slides its children up the first time they scroll into view.
 *
 *   <Reveal>…</Reveal>                         a plain <div>
 *   <Reveal as="li" delay={i}>…</Reveal>        one card of a staggered list
 *   <Reveal className="col-md-6">…</Reveal>     works as a grid column too
 *
 * `delay` is the item's place in a group (0, 1, 2…); each step waits 0.1s,
 * so a row of cards appears one after another instead of all at once.
 * The look itself is in ui.css (.sd-reveal).
 */
export default function Reveal({ as: Tag = 'div', delay = 0, className = '', style, children, ...rest }) {
  const [ref, inView] = useInView()
  return (
    <Tag
      ref={ref}
      className={`sd-reveal ${inView ? 'is-visible' : ''} ${className}`}
      style={{ ...style, '--sd-reveal-delay': `${delay * 0.1}s` }}
      {...rest}
    >
      {children}
    </Tag>
  )
}
