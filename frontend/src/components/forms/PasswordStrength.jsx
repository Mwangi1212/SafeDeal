import './forms.css'

const LEVELS = [
  { label: 'Too weak', tone: 'red' },
  { label: 'Weak', tone: 'red' },
  { label: 'Fair', tone: 'amber' },
  { label: 'Good', tone: 'green' },
  { label: 'Strong', tone: 'green' },
]

// Patterns that make a password easy to guess, however long it is.
const COMMON = /(password|passw0rd|qwerty|asdf|letmein|welcome|safedeal|admin|1234|abcd|kenya|nairobi)/i

/**
 * Estimate how hard a password is to guess, from 0 (too weak) to 4 (strong).
 *
 * A simple guide while typing, not a guarantee: length and variety count up,
 * common words, sequences, repeats and your own name or email count down.
 * The server's validators make the final decision.
 */
export function passwordScore(password, personal = []) {
  if (!password) return 0
  let score = 0
  if (password.length >= 10) score += 1
  if (password.length >= 14) score += 1
  const kinds = [/[a-z]/, /[A-Z]/, /\d/, /[^A-Za-z0-9]/].filter((re) => re.test(password)).length
  if (kinds >= 2) score += 1
  if (kinds >= 3) score += 1
  if (password.length >= 18 && kinds >= 2) score += 1 // long passphrases are strong too

  const lower = password.toLowerCase()
  const mentionsYou = personal
    .map((p) => String(p || '').toLowerCase().split('@')[0])
    .some((p) => p.length >= 3 && lower.includes(p))
  if (COMMON.test(password) || /(.)\1{2,}/.test(password) || mentionsYou) score = Math.min(score, 1)
  if (password.length < 10) score = Math.min(score, 1)
  return Math.max(0, Math.min(4, score))
}

/** Four-segment strength bar with a label, announced politely to screen readers. */
export default function PasswordStrength({ password, personal }) {
  if (!password) return null
  const score = passwordScore(password, personal)
  const level = LEVELS[score]
  return (
    <div className={`sd-strength is-${level.tone}`}>
      <div className="sd-strength-bar" aria-hidden="true">
        {[1, 2, 3, 4].map((n) => <span key={n} className={n <= Math.max(score, 1) ? 'is-on' : ''} />)}
      </div>
      <span className="sd-strength-label" aria-live="polite">
        Password strength: <strong>{level.label}</strong>
      </span>
    </div>
  )
}
