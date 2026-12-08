/**
 * Quick phone check while typing. Mirrors apps/accounts/phone.py, but the
 * server's check is the one that counts: this only gives faster feedback.
 *
 * Accepts Kenyan local numbers (0712 345 678), 254712345678, or any number
 * written with + and a country code (+44 20 7946 0958).
 */
export function phoneError(raw) {
  let number = String(raw ?? '').replace(/[\s\-().]/g, '')
  if (!number) return 'Enter your phone number.'
  if (number.startsWith('00')) number = `+${number.slice(2)}`
  else if (number.startsWith('0') && number.length === 10) number = `+254${number.slice(1)}`
  else if (number.startsWith('254') && number.length === 12) number = `+${number}`

  const valid = /^\+[1-9]\d{7,14}$/.test(number) && (!number.startsWith('+254') || /^\+254[17]\d{8}$/.test(number))
  return valid ? '' : 'Enter a valid phone number, e.g. 0712 345 678 or +254712345678.'
}
