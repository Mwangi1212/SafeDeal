import './forms.css'

/**
 * "Step 1 of 2" progress for multi-step flows such as sign-up.
 *
 *   <StepIndicator steps={SIGNUP_STEPS} current={0} />
 *
 * Finished steps show a tick, the current one is highlighted, and screen
 * readers hear e.g. "Step 2 of 2: Verify email (current)".
 */
export default function StepIndicator({ steps, current }) {
  return (
    <ol className="sd-steps-mini" aria-label="Sign-up progress">
      {steps.map((label, i) => {
        const state = i < current ? 'done' : i === current ? 'current' : 'upcoming'
        return (
          <li key={label} className={`is-${state}`} aria-current={state === 'current' ? 'step' : undefined}>
            <span className="sd-steps-mini-dot">
              {state === 'done' ? <i className="bi bi-check-lg" aria-hidden="true" /> : i + 1}
            </span>
            <span className="sd-steps-mini-label">
              <span className="visually-hidden">Step {i + 1} of {steps.length}: </span>
              {label}
              {state === 'done' && <span className="visually-hidden"> (done)</span>}
            </span>
          </li>
        )
      })}
    </ol>
  )
}

/** The sign-up journey. */
export const SIGNUP_STEPS = ['Your details', 'Verify email']
