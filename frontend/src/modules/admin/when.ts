import { formatDateTime } from '../services/labels'

/** Date et heure lisibles, ou un tiret quand la valeur est absente. */
export const when = (value: string | null | undefined) => formatDateTime(value)
