import { useMutation, useQuery } from '@tanstack/react-query'
import { Flag, UserX } from 'lucide-react'
import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Container } from '../../../components/ui/Container'
import { Field, FormAlert, SelectInput, TextArea } from '../../../components/ui/Form'
import { paths } from '../../../routes/paths'
import { ApiError } from '../../../services/api'
import { useAuth } from '../../auth/useAuth'
import { professionalApi } from '../api'
import { Card } from '../../../components/ui/Card'
import { ReviewsSection } from '../../services/components/ReviewsSection'
import { ProfileView } from '../components/ProfileView'
import { ArtistSpace } from '../../feed/components/ArtistSpace'

const REASONS = [
  { value: 'FAKE_PROFILE', label: 'Faux profil ou usurpation' },
  { value: 'FRAUD', label: 'Tentative d’arnaque' },
  { value: 'INAPPROPRIATE', label: 'Contenu inapproprié' },
  { value: 'OTHER', label: 'Autre' },
]

function ReportForm({ slug, onClose }: { slug: string; onClose: () => void }) {
  const [reason, setReason] = useState('FAKE_PROFILE')
  const [details, setDetails] = useState('')
  const report = useMutation({ mutationFn: () => professionalApi.report(slug, { reason, details }) })

  if (report.isSuccess) {
    return <FormAlert tone="success">Merci, votre signalement sera examiné par l’administration.</FormAlert>
  }
  return (
    <form
      className="space-y-3"
      onSubmit={(event) => {
        event.preventDefault()
        report.mutate()
      }}
    >
      <Field label="Motif du signalement">
        {({ inputId }) => (
          <SelectInput id={inputId} value={reason} onChange={(e) => setReason(e.target.value)}>
            {REASONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </SelectInput>
        )}
      </Field>
      <Field label="Précisions" optional>
        {({ inputId }) => <TextArea id={inputId} rows={3} maxLength={1000} value={details} onChange={(e) => setDetails(e.target.value)} />}
      </Field>
      {report.isError && (
        <FormAlert tone="error">{report.error instanceof ApiError ? report.error.message : 'Envoi impossible.'}</FormAlert>
      )}
      <div className="flex gap-2">
        <Button type="submit" disabled={report.isPending}>
          {report.isPending ? 'Envoi…' : 'Envoyer le signalement'}
        </Button>
        <Button variant="ghost" onClick={onClose}>
          Annuler
        </Button>
      </div>
    </form>
  )
}

export function PublicProfilePage() {
  const { slug = '' } = useParams()
  const { status } = useAuth()
  const [reporting, setReporting] = useState(false)
  const profile = useQuery({ queryKey: ['public-profile', slug], queryFn: () => professionalApi.publicProfile(slug) })

  if (profile.isPending) {
    return (
      <p role="status" className="py-24 text-center text-muted">
        Chargement du profil…
      </p>
    )
  }

  if (profile.isError) {
    const notFound = profile.error instanceof ApiError && profile.error.status === 404
    return (
      <Container className="flex max-w-xl flex-col items-center py-20 text-center">
        <UserX aria-hidden="true" className="mb-4 size-12 text-muted" />
        <h1 className="text-2xl font-bold text-primary-900">{notFound ? 'Profil introuvable' : 'Profil indisponible'}</h1>
        <p className="mt-2 text-muted">
          {notFound
            ? 'Ce profil n’existe pas ou n’est pas publié.'
            : 'Le profil n’a pas pu être chargé. Vérifiez votre connexion puis réessayez.'}
        </p>
        <ButtonLink to={paths.home} variant="secondary" className="mt-6">
          Retour à l’accueil
        </ButtonLink>
      </Container>
    )
  }

  const actions =
    status === 'authenticated' ? (
      reporting ? (
        <ReportForm slug={slug} onClose={() => setReporting(false)} />
      ) : (
        <Button variant="ghost" className="min-h-9 px-2 text-sm" onClick={() => setReporting(true)}>
          <Flag aria-hidden="true" className="size-4" />
          Signaler ce profil
        </Button>
      )
    ) : (
      <p className="text-sm text-muted">
        <Link to={paths.login} state={{ from: `/professionnels/${slug}` }} className="text-primary-700 underline">
          Connectez-vous
        </Link>{' '}
        pour signaler ce profil.
      </p>
    )

  return (
    <Container className="max-w-3xl py-4">
      <ArtistSpace
        slug={slug}
        name={profile.data.public_name}
        info={
          <>
            <ProfileView profile={profile.data} actions={actions} titleAs="h2" />
            <Card className="mt-6 space-y-3">
              <h2 className="text-lg font-semibold text-primary-900">Avis des clients</h2>
              <ReviewsSection slug={slug} />
            </Card>
          </>
        }
      />
    </Container>
  )
}
