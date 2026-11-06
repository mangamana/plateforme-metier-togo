import { BadgeCheck, Clock, Images } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { ProposalStatusBadge } from '../../../components/common/StatusBadge'
import { ReputationLine } from '../../../components/common/Rating'
import { Card } from '../../../components/ui/Card'
import type { Proposal } from '../../../types/services'
import { formatDate, formatXof } from '../../../utils/format'
import { links } from '../links'

/** Carte d'une proposition : les éléments utiles à la comparaison (prix, délai, réputation). */
export function ProposalCard({
  proposal,
  showRequest,
  actions,
  highlight,
}: {
  proposal: Proposal
  /** Côté professionnel, on rappelle la demande concernée. */
  showRequest?: boolean
  actions?: ReactNode
  highlight?: boolean
}) {
  const pro = proposal.professional
  return (
    <Card className={highlight ? 'space-y-3 ring-2 ring-primary-600' : 'space-y-3'}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          {showRequest && (
            <p className="text-sm font-medium text-primary-900">
              <Link to={links.proposalDetail(proposal.id)} className="hover:underline">
                {proposal.request.title}
              </Link>
            </p>
          )}
          {!showRequest && (
            <h3 className="flex items-center gap-1.5 text-base font-semibold text-primary-900">
              <Link to={links.proposalDetail(proposal.id)} className="hover:underline">
                {pro.name}
              </Link>
              {pro.phone_verified && <BadgeCheck aria-label="Téléphone vérifié" className="size-4 text-primary-600" />}
            </h3>
          )}
          {!showRequest && <p className="text-sm text-muted">{pro.title || pro.profession}</p>}
        </div>
        <ProposalStatusBadge status={proposal.status} />
      </div>
      <p className="text-2xl font-bold text-primary-800">{formatXof(proposal.amount)}</p>
      <div className="flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted">
        <span className="inline-flex items-center gap-1">
          <Clock aria-hidden="true" className="size-4" />
          {proposal.delay_days} jour{proposal.delay_days > 1 ? 's' : ''}
        </span>
        {proposal.available_from && <span>Disponible dès le {formatDate(proposal.available_from)}</span>}
        {!showRequest && (
          <span className="inline-flex items-center gap-1">
            <Images aria-hidden="true" className="size-4" />
            {pro.portfolio_count} réalisation{pro.portfolio_count > 1 ? 's' : ''}
          </span>
        )}
      </div>
      {!showRequest && <ReputationLine reputation={pro.reputation} />}
      <p className="line-clamp-3 text-sm">{proposal.description}</p>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </Card>
  )
}
