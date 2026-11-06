/**
 * Indicatifs proposés à la saisie. Le Togo est sélectionné par défaut.
 * La validation définitive (numéro existant pour le pays) est faite par le backend.
 */
export type Country = {
  iso: string
  name: string
  dialCode: string
  /** Pays où le « 0 » initial de la forme nationale disparaît au format international. */
  dropsLeadingZero: boolean
}

export const COUNTRIES: Country[] = [
  { iso: 'TG', name: 'Togo', dialCode: '228', dropsLeadingZero: false },
  { iso: 'BJ', name: 'Bénin', dialCode: '229', dropsLeadingZero: false },
  { iso: 'GH', name: 'Ghana', dialCode: '233', dropsLeadingZero: true },
  { iso: 'BF', name: 'Burkina Faso', dialCode: '226', dropsLeadingZero: false },
  { iso: 'CI', name: "Côte d'Ivoire", dialCode: '225', dropsLeadingZero: false },
  { iso: 'NE', name: 'Niger', dialCode: '227', dropsLeadingZero: false },
  { iso: 'NG', name: 'Nigeria', dialCode: '234', dropsLeadingZero: true },
  { iso: 'FR', name: 'France', dialCode: '33', dropsLeadingZero: true },
]

export const DEFAULT_COUNTRY = 'TG'

export function onlyDigits(value: string): string {
  return value.replace(/\D/g, '')
}

/** « 90 12 34 56 » + Togo → « +22890123456 ». */
export function toInternational(countryIso: string, nationalNumber: string): string {
  const country = COUNTRIES.find((c) => c.iso === countryIso) ?? COUNTRIES[0]
  let digits = onlyDigits(nationalNumber)
  if (country.dropsLeadingZero) digits = digits.replace(/^0/, '')
  return `+${country.dialCode}${digits}`
}

/** « +22890123456 » → « +228 90 12 34 56 » (affichage). */
export function formatPhone(international: string): string {
  const country = COUNTRIES.find((c) => international.startsWith(`+${c.dialCode}`))
  if (!country) return international
  const national = international.slice(country.dialCode.length + 1)
  return `+${country.dialCode} ${national.replace(/(\d{2})(?=\d)/g, '$1 ')}`
}
