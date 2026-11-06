import { CircleCheck, CircleDashed, ExternalLink, Images, MapPin, PenLine, Star, UserRound } from 'lucide-react'
import { useState } from 'react'
import { Badge } from '../../../components/ui/Badge'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { FormAlert, SelectInput } from '../../../components/ui/Form'
import { ProgressBar } from '../../../components/ui/ProgressBar'
import { paths } from '../../../routes/paths'
import type { AvailabilityStatus, ProfessionalProfile } from '../../../types/profile'
import { professionalApi } from '../api'
import { ProfessionalGate } from '../components/ProfessionalGate'
import { AVAILABILITY_OPTIONS } from '../labels'
import { useProfileMutation } from '../useSaveProfile'

const STATUS_TONE = { DRAFT: 'neutral', PUBLISHED: 'success', SUSPENDED: 'danger', ARCHIVED: 'neutral' } as const

function QuickAvailability({ profile }: { profile: ProfessionalProfile }) {
  const [status, setStatus] = useState<AvailabilityStatus>(profile.availability_status)
  const save = useProfileMutation(professionalApi.updateAvailability)
  return (
    <div className="flex flex-wrap items-center gap-2">
      <SelectInput
        value={status}
        aria-label="Ma disponibilité"
        className="w-48"
        onChange={(event) => setStatus(event.target.value as AvailabilityStatus)}
      >
        {AVAILABILITY_OPTIONS.filter((option) => option.value !== 'FROM_DATE' || profile.availability_status === 'FROM_DATE').map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </SelectInput>
      <Button
        variant="secondary"
        disabled={save.isPending || (status === profile.availability_status && profile.availability_updated_at !== null)}
        onClick={() => save.mutate({ availability_status: status, availability_message: profile.availability_message })}
      >
        {save.isPending ? 'Enregistrement…' : 'Mettre à jour'}
      </Button>
      {save.isSuccess && <span className="text-sm text-success" role="status">Disponibilité mise à jour.</span>}
    </div>
  )
}

function Dashboard({ profile }: { profile: ProfessionalProfile }) {
  const missing = profile.completion.criteria.filter((criterion) => !criterion.done)
  const stats = [
    { label: 'Réalisations publiques', value: profile.counts.portfolio_public },
    { label: 'Compétences', value: profile.counts.skills },
    { label: 'Expériences et qualifications', value: profile.counts.experiences + profile.counts.qualifications },
    { label: 'Zones d’intervention', value: profile.counts.service_areas },
  ]

  return (
    <Container className="space-y-6 py-10">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
        <div className="size-20 shrink-0 overflow-hidden rounded-full border border-line bg-sand-100">
          {profile.profile_photo_thumbnail_url ? (
            <img src={profile.profile_photo_thumbnail_url} alt="Ma photo de profil" className="size-full object-cover" />
          ) : (
            <UserRound aria-hidden="true" className="m-auto mt-5 size-10 text-muted" />
          )}
        </div>
        <div className="min-w-0 flex-1">
          <p className="text-sm font-medium text-accent-700">Espace professionnel</p>
          <h1 className="text-2xl font-bold text-primary-900">{profile.public_name}</h1>
          <p className="text-ink">{profile.main_profession?.name ?? 'Métier principal non renseigné'}</p>
          <p className="flex items-center gap-1 text-sm text-muted">
            <MapPin aria-hidden="true" className="size-4" />
            {profile.public_location || 'Localisation non renseignée'}
          </p>
        </div>
        <Badge tone={STATUS_TONE[profile.visibility_status]} className="self-start sm:self-auto">
          {profile.publication.status_label}
        </Badge>
      </div>

      {profile.visibility_status === 'SUSPENDED' && (
        <FormAlert tone="error">
          Votre profil est suspendu par l’administration{profile.publication.suspension_reason ? ` : ${profile.publication.suspension_reason}` : ''}.
        </FormAlert>
      )}

      <div className="grid gap-6 lg:grid-cols-[1.4fr_1fr]">
        <Card className="space-y-4">
          <ProgressBar value={profile.completion.percentage} label="Complétion du profil" />
          {missing.length > 0 ? (
            <ul className="space-y-1" aria-label="À compléter">
              {missing.map((criterion) => (
                <li key={criterion.key} className="flex items-center gap-2 text-sm text-muted">
                  <CircleDashed aria-hidden="true" className="size-4" />
                  {criterion.label} <span className="text-xs">(+{criterion.weight} %)</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="flex items-center gap-2 text-sm text-success">
              <CircleCheck aria-hidden="true" className="size-4" />
              Votre profil est complet.
            </p>
          )}
          <div className="flex flex-wrap gap-2">
            <ButtonLink to={paths.professionalProfile}>
              <PenLine aria-hidden="true" className="size-4" />
              Compléter mon profil
            </ButtonLink>
            {profile.visibility_status === 'PUBLISHED' && (
              <ButtonLink to={`/professionnels/${profile.slug}`} variant="secondary">
                <ExternalLink aria-hidden="true" className="size-4" />
                Ma page publique
              </ButtonLink>
            )}
          </div>
        </Card>

        <Card className="space-y-3">
          <h2 className="font-semibold">Disponibilité</h2>
          <QuickAvailability profile={profile} />
          {profile.availability_updated_at === null && (
            <p className="text-xs text-muted">Indiquez votre disponibilité pour informer vos futurs clients.</p>
          )}
        </Card>
      </div>

      <Card className="space-y-3">
        <h2 className="font-semibold">Mon activité</h2>
        <div className="flex flex-wrap gap-2">
          <ButtonLink to={paths.availableRequests}>Demandes disponibles</ButtonLink>
          <ButtonLink to={paths.myProposals} variant="secondary">
            Mes propositions
          </ButtonLink>
          <ButtonLink to={paths.myJobs} variant="secondary">
            Mes prestations
          </ButtonLink>
          <ButtonLink to={paths.professionalReviews} variant="secondary">
            Avis reçus
          </ButtonLink>
          <ButtonLink to={paths.conversations} variant="secondary">
            Messages
          </ButtonLink>
        </div>
      </Card>

      <section aria-labelledby="stats-title">
        <h2 id="stats-title" className="sr-only">
          Mes chiffres
        </h2>
        <ul className="grid grid-cols-2 gap-3 md:grid-cols-4">
          {stats.map((stat) => (
            <li key={stat.label} className="rounded-2xl border border-line bg-white p-4">
              <p className="text-2xl font-bold text-primary-900">{stat.value}</p>
              <p className="text-sm text-muted">{stat.label}</p>
            </li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="shortcuts-title" className="space-y-3">
        <h2 id="shortcuts-title" className="font-semibold">
          Raccourcis
        </h2>
        <ul className="grid gap-3 sm:grid-cols-3">
          <li>
            <ButtonLink to={paths.professionalPortfolio} variant="secondary" className="w-full justify-start">
              <Images aria-hidden="true" className="size-4" />
              Mon portfolio
            </ButtonLink>
          </li>
          <li>
            <ButtonLink to={paths.professionalSkills} variant="secondary" className="w-full justify-start">
              <Star aria-hidden="true" className="size-4" />
              Mes compétences
            </ButtonLink>
          </li>
          <li>
            <ButtonLink to={`${paths.professionalProfile}?etape=8`} variant="secondary" className="w-full justify-start">
              <ExternalLink aria-hidden="true" className="size-4" />
              Prévisualiser et publier
            </ButtonLink>
          </li>
        </ul>
      </section>
    </Container>
  )
}

export function ProfessionalDashboardPage() {
  return <ProfessionalGate>{(profile) => <Dashboard profile={profile} />}</ProfessionalGate>
}
