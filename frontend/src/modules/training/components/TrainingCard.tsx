import { CalendarDays, Clock, MapPin, Users } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { Badge } from '../../../components/ui/Badge'
import { Card } from '../../../components/ui/Card'
import type { ApplicationStatus, TrainingCard as TrainingCardData, TrainingStatus } from '../../../types/training'
import { formatDate } from '../../../utils/format'
import { APPLICATION_STATUS, TRAINING_STATUS, priceLabel } from '../labels'
import { trainingLinks } from '../links'

export function TrainingStatusBadge({ status }: { status: TrainingStatus }) {
  const { label, tone } = TRAINING_STATUS[status]
  return <Badge tone={tone}>{label}</Badge>
}

export function ApplicationStatusBadge({ status }: { status: ApplicationStatus }) {
  const { label, tone } = APPLICATION_STATUS[status]
  return <Badge tone={tone}>{label}</Badge>
}

/** Carte d'une formation (catalogue, page formateur, centre) : même présentation partout. */
export function TrainingCard({
  training,
  to,
  footer,
  showStatus,
}: {
  training: TrainingCardData
  to?: string
  footer?: ReactNode
  showStatus?: boolean
}) {
  const href = to ?? trainingLinks.detail(training.id)
  return (
    <Card className="relative flex h-full flex-col gap-3 overflow-hidden p-0 transition-shadow hover:shadow-md">
      {training.cover_image ? (
        <img src={training.cover_image} alt="" loading="lazy" className="h-36 w-full object-cover" />
      ) : (
        <div aria-hidden="true" className="h-2 w-full bg-gradient-to-r from-primary-700 via-accent-400 to-accent-500" />
      )}
      <div className="flex flex-1 flex-col gap-3 p-5 pt-3">
        <div className="flex flex-wrap items-center gap-1.5">
          <Badge tone="primary">{training.category.name}</Badge>
          <Badge>{training.level_label}</Badge>
          <Badge>{training.modality_label}</Badge>
          {showStatus ? (
            <TrainingStatusBadge status={training.status} />
          ) : (
            training.status === 'FULL' && <Badge tone="warning">Complète</Badge>
          )}
        </div>
        <h2 className="text-lg font-semibold leading-snug text-primary-900">
          <Link to={href} className="after:absolute after:inset-0 hover:underline focus-visible:outline-none">
            {training.title}
          </Link>
        </h2>
        <p className="text-sm text-muted">Par {training.provider.name}</p>
        <ul className="space-y-1 text-sm text-muted">
          {training.start_date && (
            <li className="flex items-center gap-1.5">
              <CalendarDays aria-hidden="true" className="size-4" />
              Début le {formatDate(training.start_date)}
            </li>
          )}
          {(training.duration_hours || training.duration_label) && (
            <li className="flex items-center gap-1.5">
              <Clock aria-hidden="true" className="size-4" />
              {[training.duration_label, training.duration_hours ? `${training.duration_hours} h` : ''].filter(Boolean).join(' · ')}
            </li>
          )}
          {training.location_label && (
            <li className="flex items-center gap-1.5">
              <MapPin aria-hidden="true" className="size-4" />
              {training.location_label}
            </li>
          )}
          <li className="flex items-center gap-1.5">
            <Users aria-hidden="true" className="size-4" />
            {training.seats_left > 0 ? `${training.seats_left} place${training.seats_left > 1 ? 's' : ''} disponible${training.seats_left > 1 ? 's' : ''}` : 'Aucune place disponible'}
          </li>
        </ul>
        <p className="mt-auto text-lg font-bold text-primary-800">{priceLabel(training.price, training.is_free)}</p>
        {footer && <div className="relative z-10 flex flex-wrap items-center gap-2">{footer}</div>}
      </div>
    </Card>
  )
}
