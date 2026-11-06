import { useQuery } from '@tanstack/react-query'
import { BadgeCheck } from 'lucide-react'
import { useParams } from 'react-router'
import { LoadingState } from '../../../components/common/EmptyState'
import { ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { paths } from '../../../routes/paths'
import { jobsApi } from '../api'
import { OfferCard } from '../components/OfferCard'

/** Profil public d'un recruteur (organisation) et de ses offres ouvertes. */
export function RecruiterPublicPage() {
  const { slug = '' } = useParams()
  const page = useQuery({ queryKey: ['jobs', 'recruiter', slug], queryFn: () => jobsApi.recruiter(slug) })
  if (page.isPending) return <LoadingState />
  if (page.isError) {
    return (
      <Container className="max-w-xl space-y-4 py-16 text-center">
        <h1 className="text-2xl font-bold text-primary-900">Recruteur introuvable</h1>
        <ButtonLink to={paths.jobs}>Voir les offres</ButtonLink>
      </Container>
    )
  }
  const { recruiter, offers } = page.data
  return (
    <Container className="max-w-4xl space-y-6 py-8">
      <Card className="space-y-3">
        <p className="text-sm font-medium text-accent-700">{recruiter.type_label}</p>
        <h1 className="flex items-center gap-2 text-2xl font-bold text-primary-900">
          {recruiter.logo && <img src={recruiter.logo} alt="" className="size-10 rounded-lg object-cover" />}
          {recruiter.organization_name}
          {recruiter.verified && <BadgeCheck aria-label="Organisation vérifiée" className="size-6 text-primary-600" />}
        </h1>
        {recruiter.description && <p className="whitespace-pre-line">{recruiter.description}</p>}
        <ul className="space-y-1 text-sm text-muted">
          {recruiter.location_label && <li>{recruiter.location_label}</li>}
          {recruiter.website && <li><a href={recruiter.website} target="_blank" rel="noopener noreferrer nofollow" className="text-primary-800 underline">Site web</a></li>}
        </ul>
        {!recruiter.verified && <p className="text-xs text-muted">Cette organisation n’a pas encore été vérifiée par Artimets.</p>}
      </Card>
      <section aria-labelledby="open-offers" className="space-y-3">
        <h2 id="open-offers" className="text-lg font-semibold text-primary-900">Offres ouvertes</h2>
        {offers.length === 0 && <p className="text-sm text-muted">Aucune offre ouverte pour le moment.</p>}
        <ul className="grid gap-4 sm:grid-cols-2">{offers.map((offer) => <li key={offer.id}><OfferCard offer={offer} /></li>)}</ul>
      </section>
    </Container>
  )
}
