import { CalendarDays, MapPin, MessagesSquare, Wallet } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { RequestStatusBadge, UrgencyBadge } from '../../../components/common/StatusBadge'
import { Badge } from '../../../components/ui/Badge'
import { Card } from '../../../components/ui/Card'
import type { ClientRequest, ProRequest } from '../../../types/services'
import { formatDate } from '../../../utils/format'
import { budgetLabel } from '../labels'

/** Carte d'une demande : même présentation côté client et côté professionnel. */
export function RequestCard({
  request,
  to,
  footer,
}: {
  request: ClientRequest | ProRequest
  to: string
  footer?: ReactNode
}) {
  return (
    <Card className="space-y-3 transition-shadow hover:shadow-md">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h2 className="text-lg font-semibold text-primary-900">
          <Link to={to} className="after:absolute after:inset-0 hover:underline focus-visible:outline-none">
            {request.title}
          </Link>
        </h2>
        <div className="flex flex-wrap gap-1.5">
          <UrgencyBadge urgency={request.urgency} />
          <RequestStatusBadge status={request.status} />
        </div>
      </div>
      <p className="line-clamp-2 text-sm text-muted">{request.description}</p>
      <div className="flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted">
        <Badge tone="primary">{request.profession?.name ?? request.category.name}</Badge>
        {request.location_label && (
          <span className="inline-flex items-center gap-1">
            <MapPin aria-hidden="true" className="size-4" />
            {request.location_label}
          </span>
        )}
        <span className="inline-flex items-center gap-1">
          <Wallet aria-hidden="true" className="size-4" />
          {budgetLabel(request)}
        </span>
        {request.desired_date && (
          <span className="inline-flex items-center gap-1">
            <CalendarDays aria-hidden="true" className="size-4" />
            Pour le {formatDate(request.desired_date)}
          </span>
        )}
        <span className="inline-flex items-center gap-1">
          <MessagesSquare aria-hidden="true" className="size-4" />
          {request.proposals_count} proposition{request.proposals_count > 1 ? 's' : ''}
        </span>
      </div>
      {footer && <div className="relative z-10 flex flex-wrap items-center gap-2">{footer}</div>}
    </Card>
  )
}
