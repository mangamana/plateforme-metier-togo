/** Formatage local (Togo) : montants en FCFA, dates en français. */

const xof = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 0 })

export function formatXof(amount: number | null | undefined): string {
  return amount == null ? '' : `${xof.format(amount)} FCFA`
}

/** « 5 000 – 25 000 FCFA », « À partir de 5 000 FCFA », ou chaîne vide. */
export function formatPriceRange(min: number | null, max: number | null): string {
  if (min != null && max != null) return min === max ? formatXof(min) : `${xof.format(min)} – ${formatXof(max)}`
  if (min != null) return `À partir de ${formatXof(min)}`
  if (max != null) return `Jusqu'à ${formatXof(max)}`
  return ''
}

export function formatMonthYear(isoDate: string | null | undefined): string {
  if (!isoDate) return ''
  return new Date(`${isoDate}T00:00:00`).toLocaleDateString('fr-FR', { month: 'long', year: 'numeric' })
}

export function formatDate(isoDate: string | null | undefined): string {
  if (!isoDate) return ''
  return new Date(isoDate.length === 10 ? `${isoDate}T00:00:00` : isoDate).toLocaleDateString('fr-FR')
}

/** Valeur d'un champ numérique facultatif : '' → null. */
export function optionalNumber(value: string | number | null | undefined): number | null {
  if (value === '' || value == null) return null
  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : null
}
