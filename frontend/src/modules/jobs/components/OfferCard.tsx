import { CalendarDays, MapPin, Siren, Users, Wallet } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { Badge } from '../../../components/ui/Badge'
import { Card } from '../../../components/ui/Card'
import type { JobApplicationStatus, OpportunityCard, OpportunityStatus } from '../../../types/jobs'
import { formatDate } from '../../../utils/format'
import { APPLICATION_STATUS, OFFER_STATUS } from '../labels'
import { jobLinks } from '../links'

export function OfferStatusBadge({ status }: { status: OpportunityStatus }) {
  const { label, tone } = OFFER_STATUS[status]
  return <Badge tone={tone}>{label}</Badge>
}

export function ApplicationStatusBadge({ status }: { status: JobApplicationStatus }) {
  const { label, tone } = APPLICATION_STATUS[status]
  return <Badge tone={tone}>{label}</Badge>
}

/** Carte d'une offre ou d'une mission. Le besoin urgent est signalé, sans changer le classement. */
export function OfferCard({
  offer,
  to,
  footer,
  showStatus,
}: {
  offer: OpportunityCard
  to?: string
  footer?: ReactNode
  showStatus?: boolean
}) {
  return (
    <Card className="relative flex h-full flex-col gap-3 transition-shadow hover:shadow-md">
      <div className="flex flex-wrap items-center gap-1.5">
        <Badge tone="primary">{offer.type_label}</Badge>
        <Badge>{offer.work_mode_label}</Badge>
        {offer.is_urgent && (
          <Badge tone="danger" icon={<Siren aria-hidden="true" className="size-3.5" />}>
            Besoin urgent
          </Badge>
        )}
        {showStatus && <OfferStatusBadge status={offer.status} />}
      </div>
      <h2 className="text-lg font-semibold leading-snug text-primary-900">
        <Link to={to ?? jobLinks.detail(offer)} className="after:absolute after:inset-0 hover:underline focus-visible:outline-none">
          {offer.title}
        </Link>
      </h2>
      <p className="text-sm text-muted">
        {offer.poster.name}
        {offer.poster.verified ? ' · vérifié' : ''}
      </p>
      <ul className="space-y-1 text-sm text-muted">
        <li className="flex items-center gap-1.5">
          <Wallet aria-hidden="true" className="size-4" />
          {offer.compensation.label}
        </li>
        {offer.location_label && (
          <li className="flex items-center gap-1.5">
            <MapPin aria-hidden="true" className="size-4" />
            {offer.location_label}
          </li>
        )}
        {offer.start_date && (
          <li className="flex items-center gap-1.5">
            <CalendarDays aria-hidden="true" className="size-4" />
            Début le {formatDate(offer.start_date)}
          </li>
        )}
        <li className="flex items-center gap-1.5">
          <Users aria-hidden="true" className="size-4" />
          {offer.positions} poste{offer.positions > 1 ? 's' : ''}
          {offer.application_deadline ? ` · avant le ${formatDate(offer.application_deadline)}` : ''}
        </li>
      </ul>
      {offer.notice && <p className="rounded-xl bg-sand-50 p-2 text-xs text-muted">{offer.notice}</p>}
      {footer && <div className="relative z-10 mt-auto flex flex-wrap items-center gap-2">{footer}</div>}
    </Card>
  )
}
