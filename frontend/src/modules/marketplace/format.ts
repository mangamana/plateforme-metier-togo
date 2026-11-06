import type { Listing } from '../../types/phase8'
import { formatXof } from '../../utils/format'

export function priceLabel(listing: Pick<Listing, 'price' | 'kind' | 'period_label'>) {
  return `${formatXof(listing.price)}${listing.kind === 'RENTAL' ? ` ${listing.period_label}` : ''}`
}
