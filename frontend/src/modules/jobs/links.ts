import { paths } from '../../routes/paths'
import type { OpportunityCard } from '../../types/jobs'

export const jobLinks = {
  detail: (offer: Pick<OpportunityCard, 'id' | 'kind'>) =>
    (offer.kind === 'MISSION' ? paths.missionDetail : paths.jobDetail).replace(':id', offer.id),
  recruiter: (slug: string) => paths.recruiterPublic.replace(':slug', slug),
  manage: (id: string) => paths.recruiterOffer.replace(':id', id),
  edit: (id: string) => paths.recruiterEditOffer.replace(':id', id),
}
