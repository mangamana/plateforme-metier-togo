/** Numéro lisible : +22890123456 → +228 90 12 34 56. */
export function prettyPhone(phone: string) {
  const match = phone.match(/^(\+228)(\d{2})(\d{2})(\d{2})(\d{2})$/)
  return match ? `${match[1]} ${match[2]} ${match[3]} ${match[4]} ${match[5]}` : phone
}
