import { useQuery } from '@tanstack/react-query'
import { BadgeCheck, Building2, MapPin, ShieldAlert, ShieldCheck } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { EmptyState, ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Pagination } from '../../../components/common/Pagination'
import { ReputationLine } from '../../../components/common/Rating'
import { Badge } from '../../../components/ui/Badge'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { Field, FormAlert, TextInput } from '../../../components/ui/Form'
import { paths } from '../../../routes/paths'
import { ApiError } from '../../../services/api'
import { formatDate } from '../../../utils/format'
import { trainingApi } from '../api'
import { TrainingCard } from '../components/TrainingCard'
import { CERTIFICATE_NOTICE } from '../labels'
import { trainingLinks } from '../links'

export function TrainerPublicPage() {
  const { id = '' } = useParams()
  const trainer = useQuery({ queryKey: ['training', 'trainer', id], queryFn: () => trainingApi.trainer(id) })
  if (trainer.isPending) return <LoadingState />
  if (trainer.isError) {
    return (
      <Container className="max-w-xl space-y-4 py-16 text-center">
        <h1 className="text-2xl font-bold text-primary-900">Formateur introuvable</h1>
        <ButtonLink to={paths.trainings}>Retour aux formations</ButtonLink>
      </Container>
    )
  }
  const t = trainer.data
  return (
    <Container className="max-w-4xl space-y-6 py-8">
      <Card className="space-y-3">
        <p className="text-sm font-medium text-accent-700">Formateur</p>
        <h1 className="text-2xl font-bold text-primary-900">{t.name}</h1>
        {t.teaching_years != null && <p className="text-sm text-muted">{t.teaching_years} an(s) d’enseignement</p>}
        {t.presentation && <p className="whitespace-pre-line">{t.presentation}</p>}
        {t.teaching_experience && <p className="whitespace-pre-line text-sm text-muted">{t.teaching_experience}</p>}
        <div className="flex flex-wrap gap-1.5">
          {t.domains.map((domain) => <Badge key={domain} tone="primary">{domain}</Badge>)}
          {t.formats.map((format) => <Badge key={format}>{format}</Badge>)}
        </div>
        {t.reputation && <ReputationLine reputation={t.reputation} />}
        {t.professional_slug && <ButtonLink to={`/professionnels/${t.professional_slug}`} variant="secondary">Voir son portfolio professionnel et ses avis</ButtonLink>}
      </Card>
      <section aria-labelledby="its-trainings" className="space-y-3">
        <h2 id="its-trainings" className="text-lg font-semibold text-primary-900">Formations proposées</h2>
        {t.trainings.length === 0 && <p className="text-sm text-muted">Aucune formation ouverte aux inscriptions pour le moment.</p>}
        <ul className="grid gap-4 sm:grid-cols-2">
          {t.trainings.map((training) => <li key={training.id}><TrainingCard training={training} /></li>)}
        </ul>
      </section>
    </Container>
  )
}

export function CentersPage() {
  const [page, setPage] = useState(1)
  const [text, setText] = useState('')
  const centers = useQuery({ queryKey: ['training', 'centers', text, page], queryFn: () => trainingApi.centers({ q: text, page }) })
  return (
    <Container className="max-w-4xl space-y-6 py-8">
      <div>
        <p className="text-sm font-medium text-accent-700">Apprendre</p>
        <h1 className="text-2xl font-bold text-primary-900">Centres de formation</h1>
      </div>
      <div className="max-w-sm">
        <Field label="Rechercher un centre">
          {({ inputId }) => <TextInput id={inputId} type="search" value={text} onChange={(e) => { setText(e.target.value); setPage(1) }} />}
        </Field>
      </div>
      {centers.isPending && <LoadingState />}
      {centers.isError && <ErrorState error={centers.error} onRetry={() => centers.refetch()} />}
      {centers.data?.count === 0 && <EmptyState icon={Building2} title="Aucun centre de formation">Les centres apparaissent ici lorsqu’ils créent leur profil.</EmptyState>}
      <ul className="grid gap-4 sm:grid-cols-2">
        {centers.data?.results.map((center) => (
          <li key={center.id}>
            <Card className="relative h-full space-y-2 hover:shadow-md">
              <h2 className="flex items-center gap-1.5 text-lg font-semibold text-primary-900">
                <Link to={trainingLinks.center(center.slug)} className="after:absolute after:inset-0 hover:underline">{center.organization_name}</Link>
                {center.verified && <BadgeCheck aria-label="Centre vérifié" className="size-5 text-primary-600" />}
              </h2>
              {center.location_label && <p className="flex items-center gap-1 text-sm text-muted"><MapPin aria-hidden="true" className="size-4" />{center.location_label}</p>}
              <p className="line-clamp-2 text-sm text-muted">{center.description}</p>
              <p className="text-sm font-medium">{center.open_trainings} formation{center.open_trainings > 1 ? 's' : ''} ouverte{center.open_trainings > 1 ? 's' : ''}</p>
            </Card>
          </li>
        ))}
      </ul>
      {centers.data && <Pagination page={page} count={centers.data.count} onChange={setPage} />}
    </Container>
  )
}

export function CenterPublicPage() {
  const { slug = '' } = useParams()
  const center = useQuery({ queryKey: ['training', 'center', slug], queryFn: () => trainingApi.center(slug) })
  const trainings = useQuery({ queryKey: ['training', 'catalog', { organization: slug }], queryFn: () => trainingApi.catalog({ organization: slug }) })
  if (center.isPending) return <LoadingState />
  if (center.isError) {
    return (
      <Container className="max-w-xl space-y-4 py-16 text-center">
        <h1 className="text-2xl font-bold text-primary-900">Centre introuvable</h1>
        <ButtonLink to={paths.centers}>Tous les centres</ButtonLink>
      </Container>
    )
  }
  const c = center.data
  return (
    <Container className="max-w-4xl space-y-6 py-8">
      <Card className="space-y-3 overflow-hidden p-0">
        {c.cover_image && <img src={c.cover_image} alt="" className="h-40 w-full object-cover" />}
        <div className="space-y-3 p-5">
          <p className="text-sm font-medium text-accent-700">Centre de formation</p>
          <h1 className="flex items-center gap-2 text-2xl font-bold text-primary-900">
            {c.logo && <img src={c.logo} alt="" className="size-10 rounded-lg object-cover" />}
            {c.organization_name}
            {c.verified && <BadgeCheck aria-label="Centre vérifié" className="size-6 text-primary-600" />}
          </h1>
          {c.description && <p className="whitespace-pre-line">{c.description}</p>}
          <ul className="space-y-1 text-sm text-muted">
            {(c.address || c.location_label) && <li className="flex items-center gap-1.5"><MapPin aria-hidden="true" className="size-4" />{[c.address, c.location_label].filter(Boolean).join(' — ')}</li>}
            {c.phone_number && <li>Téléphone : {c.phone_number}</li>}
            {c.email && <li>E-mail : {c.email}</li>}
            {c.website && <li><a href={c.website} rel="noopener noreferrer nofollow" target="_blank" className="text-primary-800 underline">Site web</a></li>}
          </ul>
          {c.trainers.length > 0 && <p className="text-sm">Formateurs : {c.trainers.map((trainer) => <Link key={trainer.id} to={trainingLinks.trainer(trainer.id)} className="mr-2 text-primary-800 hover:underline">{trainer.name}</Link>)}</p>}
        </div>
      </Card>
      <section aria-labelledby="center-trainings" className="space-y-3">
        <h2 id="center-trainings" className="text-lg font-semibold text-primary-900">Programmes ouverts</h2>
        {trainings.data?.count === 0 && <p className="text-sm text-muted">Aucune formation ouverte aux inscriptions pour le moment.</p>}
        <ul className="grid gap-4 sm:grid-cols-2">
          {trainings.data?.results.map((training) => <li key={training.id}><TrainingCard training={training} /></li>)}
        </ul>
      </section>
    </Container>
  )
}

/** Vérification publique d'une attestation par son identifiant (sans connexion). */
export function VerifyCertificatePage() {
  const { code } = useParams()
  const navigate = useNavigate()
  const [input, setInput] = useState(code ?? '')
  const result = useQuery({
    queryKey: ['training', 'verify', code],
    queryFn: () => trainingApi.verifyCertificate(code as string),
    enabled: Boolean(code),
    retry: false,
  })
  const notFound = result.error instanceof ApiError && result.error.status === 404
  return (
    <Container className="max-w-2xl space-y-6 py-10">
      <div>
        <p className="text-sm font-medium text-accent-700">Attestations</p>
        <h1 className="text-2xl font-bold text-primary-900">Vérifier une attestation</h1>
        <p className="mt-1 text-sm text-muted">Saisissez l’identifiant imprimé sur l’attestation (ex. ART-ABCDE-FGHJK).</p>
      </div>
      <form
        className="flex items-end gap-2"
        onSubmit={(event) => {
          event.preventDefault()
          if (input.trim()) navigate(trainingLinks.verify(input.trim().toUpperCase()))
        }}
      >
        <div className="flex-1">
          <Field label="Identifiant de l’attestation">
            {({ inputId }) => <TextInput id={inputId} value={input} autoCapitalize="characters" onChange={(e) => setInput(e.target.value)} />}
          </Field>
        </div>
        <Button type="submit">Vérifier</Button>
      </form>
      {code && result.isPending && <LoadingState label="Vérification…" />}
      {notFound && (
        <FormAlert tone="error">
          <strong>Aucune attestation ne correspond à cet identifiant.</strong> Vérifiez la saisie : cette attestation n’a peut-être pas été délivrée par Artimets.
        </FormAlert>
      )}
      {result.isError && !notFound && <ErrorState error={result.error} onRetry={() => result.refetch()} />}
      {result.data && (
        <Card className="space-y-3">
          <div className="flex items-center gap-2">
            {result.data.valid ? <ShieldCheck aria-hidden="true" className="size-7 text-success" /> : <ShieldAlert aria-hidden="true" className="size-7 text-danger" />}
            <h2 className="text-lg font-bold">{result.data.valid ? 'Attestation authentique' : 'Attestation annulée'}</h2>
          </div>
          <dl className="grid gap-2 text-sm sm:grid-cols-2">
            <div><dt className="text-muted">Identifiant</dt><dd className="font-semibold">{result.data.code}</dd></div>
            <div><dt className="text-muted">Titulaire</dt><dd className="font-semibold">{result.data.learner_name}</dd></div>
            <div><dt className="text-muted">Formation</dt><dd className="font-semibold">{result.data.training_title}</dd></div>
            <div><dt className="text-muted">Organisme</dt><dd className="font-semibold">{result.data.provider_name}</dd></div>
            <div><dt className="text-muted">Période</dt><dd>{formatDate(result.data.start_date)} → {formatDate(result.data.end_date)}</dd></div>
            <div><dt className="text-muted">Délivrée le</dt><dd>{formatDate(result.data.issued_at)}</dd></div>
          </dl>
          {result.data.skills.length > 0 && <p className="text-sm">Compétences validées : {result.data.skills.map((s) => s.name).join(', ')}</p>}
          {!result.data.valid && <p className="text-sm text-danger">Cette attestation a été révoquée par l’administration.</p>}
          <p className="rounded-xl bg-sand-50 p-3 text-xs text-muted">{CERTIFICATE_NOTICE}</p>
        </Card>
      )}
    </Container>
  )
}
