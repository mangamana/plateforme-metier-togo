import { PROPOSAL_STATUS, REQUEST_STATUS, URGENCY } from '../../modules/services/labels'
import type { ProposalStatus, RequestStatus, Urgency } from '../../types/services'
import { Badge } from '../ui/Badge'

export function RequestStatusBadge({ status }: { status: RequestStatus }) {
  const { label, tone } = REQUEST_STATUS[status]
  return <Badge tone={tone}>{label}</Badge>
}

export function ProposalStatusBadge({ status }: { status: ProposalStatus }) {
  const { label, tone } = PROPOSAL_STATUS[status]
  return <Badge tone={tone}>{label}</Badge>
}

/** Affiche l'urgence seulement quand elle compte (rapide ou urgent). */
export function UrgencyBadge({ urgency }: { urgency: Urgency }) {
  if (urgency !== 'HIGH' && urgency !== 'URGENT') return null
  const { label, tone } = URGENCY[urgency]
  return <Badge tone={tone}>{label}</Badge>
}
