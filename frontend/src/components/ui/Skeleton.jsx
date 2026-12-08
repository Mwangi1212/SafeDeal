import './ui.css'

/**
 * Grey "shimmer" placeholders shown while data is loading, shaped like the
 * content that is coming (lines of text, an avatar, a card). The page keeps
 * its layout, so nothing jumps when the real content arrives.
 *
 *   <LoadingRegion label="Loading your deals…">
 *     <Skeleton variant="circle" width={48} height={48} />
 *     <SkeletonText lines={3} />
 *   </LoadingRegion>
 *
 * Accessibility: the grey boxes mean nothing to a screen reader, so they are
 * hidden from it. LoadingRegion announces its label once instead.
 * Motion: the shimmer stops for people who ask for reduced motion (the global
 * rule in styles/theme.css switches all animations off).
 */

/**
 * One placeholder block.
 * variant: 'text' (one line), 'rect' (box, e.g. a card), 'circle' (avatar).
 * width / height: numbers are pixels; strings are used as-is ('60%', '2rem').
 */
export function Skeleton({ variant = 'text', width, height, className = '' }) {
  return (
    <span
      className={`sd-skeleton sd-skeleton--${variant} ${className}`.trim()}
      style={{ width, height }}
      aria-hidden="true"
    />
  )
}

/** Several text lines; the last one is shorter, like the end of a paragraph. */
export function SkeletonText({ lines = 3 }) {
  return (
    <span className="sd-skeleton-text" aria-hidden="true">
      {Array.from({ length: lines }, (_, i) => (
        <Skeleton key={i} width={i === lines - 1 && lines > 1 ? '60%' : '100%'} />
      ))}
    </span>
  )
}

/**
 * Wraps the placeholders of one loading area and tells screen readers what
 * is happening. aria-busy marks the area as "still being filled in".
 */
export function LoadingRegion({ label = 'Loading…', className = '', children }) {
  return (
    <div className={className} role="status" aria-busy="true">
      <span className="visually-hidden">{label}</span>
      {children}
    </div>
  )
}
