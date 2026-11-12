import type { Property } from '../../types/phase9'
import { formatXof } from '../../utils/format'

export function priceText(property: Pick<Property, 'price' | 'offer'>) {
  return property.offer === 'RENT' ? `${formatXof(property.price)} par mois` : formatXof(property.price)
}
