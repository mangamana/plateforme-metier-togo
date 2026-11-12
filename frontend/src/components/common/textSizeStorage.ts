export const TEXT_SIZE_KEY = 'artimets.textSize'
export const TEXT_SIZES = [
  { value: 'normal', label: 'Texte normal' },
  { value: 'large', label: 'Texte grand' },
  { value: 'xlarge', label: 'Texte très grand' },
] as const
export type TextSize = (typeof TEXT_SIZES)[number]['value']

export function readTextSize(): TextSize {
  try {
    const value = localStorage.getItem(TEXT_SIZE_KEY)
    if (TEXT_SIZES.some((size) => size.value === value)) return value as TextSize
  } catch {
    /* stockage indisponible : taille normale */
  }
  return 'normal'
}

export function applyTextSize(size: TextSize) {
  document.documentElement.dataset.textSize = size
}

/** Applique la taille mémorisée dès le chargement (avant l'affichage, pour éviter un saut de mise en page). */
export function restoreTextSize() {
  applyTextSize(readTextSize())
}
