import { useMutation, useQueryClient } from '@tanstack/react-query'
import { BadgeCheck, CalendarDays, Clock, MapPin, Paperclip, Siren, Users, Wallet } from 'lucide-react'
import { useRef, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router'
import { ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Badge } from '../../../components/ui/Badge'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { Field, FormAlert, TextArea } from '../../../components/ui/Form'
import { paths } from '../../../routes/paths'
import type { OpportunityDetail } from '../../../types/jobs'
import { errorMessage } from '../../../utils/errors'
import { formatDate } from '../../../utils/format'
import { useAuth } from '../../auth/useAuth'
import { formatFileSize } from '../../services/labels'
import { jobsApi, useOfferDetail } from '../api'
import { ApplicationStatusBadge } from '../components/OfferCard'
import { jobLinks } from '../links'

function ApplyForm({ offer }: { offer: OpportunityDetail }) {
  const queryClient = useQueryClient()
  const [message, setMessage] = useState('')
  const [cv, setCv] = useState<File | null>(null)
  const input = useRef<HTMLInputElement>(null)
  const apply = useMutation({
    mutationFn: () => jobsApi.apply(offer.id, message.trim(), cv),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['jobs'] }),
  })
  return (
    <form
      className="space-y-3"
      onSubmit={(event) => {
        event.preventDefault()
        apply.mutate()
      }}
    >
      <h3 className="text-lg font-semibold text-primary-900">Postuler</h3>
      <p className="text-sm text-muted">Votre profil Artimets publié sera visible du recruteur. Votre téléphone ne lui est communiqué qu’en cas d’acceptation.</p>
      <Field label="Message de motivation" optional>
        {({ inputId }) => <TextArea id={inputId} rows={4} maxLength={3000} value={message} onChange={(e) => setMessage(e.target.value)} />}
      </Field>
      <div className="space-y-1">
        <input ref={input} type="file" accept="application/pdf,image/jpeg,image/png,image/webp" className="sr-only" aria-label="Joindre un CV" onChange={(e) => setCv(e.target.files?.[0] ?? null)} />
        <Button variant="secondary" onClick={() => input.current?.click()}>
          <Paperclip aria-hidden="true" className="size-4" />
          {cv ? 'Changer le CV' : 'Joindre un CV (PDF ou image)'}
        </Button>
        {cv && <p className="text-sm text-muted">{cv.name} ({formatFileSize(cv.size)})</p>}
      </div>
      {apply.isError && <FormAlert tone="error">{errorMessage(apply.error)}</FormAlert>}
      <Button type="submit" size="lg" disabled={apply.isPending} className="w-full sm:w-auto">
        {apply.isPending ? 'Envoi…' : 'Envoyer ma candidature'}
      </Button>
    </form>
  )
}

function ApplyPanel({ offer }: { offer: OpportunityDetail }) {
  const { status, user } = useAuth()
  const location = useLocation()
  if (offer.my_application) {
    return (
      <div className="space-y-2">
        <p className="text-sm text-muted">Votre candidature :</p>
        <ApplicationStatusBadge status={offer.my_application.status} />
        <div><ButtonLink to={paths.candidateApplications} variant="secondary">Suivre mes candidatures</ButtonLink></div>
      </div>
    )
  }
  if (offer.apply_blocked_reason) return <FormAlert tone="info">{offer.apply_blocked_reason}</FormAlert>
  if (status !== 'authenticated') {
    return (
      <div className="space-y-3">
        <p className="text-sm text-muted">Connectez-vous pour postuler.</p>
        <ButtonLink to={paths.login} state={{ from: location.pathname }} size="lg">Se connecter pour postuler</ButtonLink>
      </div>
    )
  }
  if (!user?.phone_verified) {
    return (
      <FormAlert tone="info">
        Vérifiez d’abord votre numéro de téléphone pour postuler.{' '}
        <Link to={paths.phoneVerification} className="font-semibold underline">Vérifier mon numéro</Link>
      </FormAlert>
    )
  }
  return <ApplyForm offer={offer} />
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="space-y-2">
      <h2 className="text-lg font-semibold text-primary-900">{title}</h2>
      <div className="whitespace-pre-line text-sm leading-relaxed">{children}</div>
    </section>
  )
}

/** Détail d'une offre d'emploi ou d'une mission (même page pour les deux familles). */
export function OfferDetailPage() {
  const { id } = useParams()
  const offer = useOfferDetail(id)

  if (offer.isPending) return <LoadingState label="Chargement de l’offre…" />
  if (offer.isError) {
    return (
      <Container className="max-w-3xl space-y-4 py-10">
        <ErrorState error={offer.error} onRetry={() => offer.refetch()} />
        <ButtonLink to={paths.jobs} variant="secondary">Retour aux offres</ButtonLink>
      </Container>
    )
  }
  const o = offer.data
  const back = o.kind === 'MISSION' ? paths.missions : paths.jobs
  return (
    <Container className="grid max-w-5xl gap-6 py-8 lg:grid-cols-[1fr_22rem]">
      <div className="space-y-6">
        <div>
          <ButtonLink to={back} variant="ghost" className="-ml-3">← {o.kind === 'MISSION' ? 'Missions' : 'Emplois'}</ButtonLink>
          <div className="mt-2 flex flex-wrap gap-1.5">
            <Badge tone="primary">{o.type_label}</Badge>
            <Badge>{o.work_mode_label}</Badge>
            <Badge>{o.category.name}</Badge>
            {o.is_urgent && <Badge tone="danger" icon={<Siren aria-hidden="true" className="size-3.5" />}>Besoin urgent</Badge>}
            {o.status === 'FILLED' && <Badge tone="success">Pourvue</Badge>}
            {o.status === 'EXPIRED' && <Badge>Expirée</Badge>}
          </div>
          <h1 className="mt-2 text-2xl font-bold text-primary-900">{o.title}</h1>
          <p className="mt-1 flex items-center gap-1.5 text-sm text-muted">
            {o.poster.slug ? (
              <Link to={jobLinks.recruiter(o.poster.slug)} className="font-medium text-primary-800 hover:underline">{o.poster.name}</Link>
            ) : (
              o.poster.name
            )}
            {o.poster.verified && <BadgeCheck aria-label="Organisation vérifiée" className="size-4 text-primary-600" />}
          </p>
        </div>
        {o.notice && <FormAlert tone="info">{o.notice}</FormAlert>}
        <Section title="Description">{o.description}</Section>
        {o.skills_detail.length > 0 && (
          <section className="space-y-2">
            <h2 className="text-lg font-semibold text-primary-900">Compétences recherchées</h2>
            <ul className="flex flex-wrap gap-1.5">{o.skills_detail.map((skill) => <li key={skill.id}><Badge tone="accent">{skill.name}</Badge></li>)}</ul>
          </section>
        )}
        {o.qualifications && <Section title="Qualifications">{o.qualifications}</Section>}
        {o.work_period && <Section title="Période et rythme de travail">{o.work_period}</Section>}
        {o.conditions && <Section title="Conditions">{o.conditions}</Section>}
        {o.selection_process && <Section title="Modalités de sélection">{o.selection_process}</Section>}
        {o.poster_about && <Section title="À propos du recruteur">{o.poster_about}</Section>}
      </div>

      <aside className="space-y-4 lg:sticky lg:top-20 lg:self-start">
        <Card className="space-y-3">
          <p className="flex items-center gap-2 text-2xl font-bold text-primary-800"><Wallet aria-hidden="true" className="size-6" />{o.compensation.label}</p>
          <ul className="space-y-1.5 text-sm">
            <li className="flex items-center gap-2"><Users aria-hidden="true" className="size-4 text-muted" />{o.positions} poste{o.positions > 1 ? 's' : ''} · {o.experience_label}</li>
            {o.start_date && <li className="flex items-center gap-2"><CalendarDays aria-hidden="true" className="size-4 text-muted" />Du {formatDate(o.start_date)}{o.end_date ? ` au ${formatDate(o.end_date)}` : ''}</li>}
            {(o.start_time || o.estimated_duration) && <li className="flex items-center gap-2"><Clock aria-hidden="true" className="size-4 text-muted" />{[o.start_time && `${o.start_time.slice(0, 5)}${o.end_time ? ` – ${o.end_time.slice(0, 5)}` : ''}`, o.estimated_duration].filter(Boolean).join(' · ')}</li>}
            {o.location_label && <li className="flex items-start gap-2"><MapPin aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-muted" />{o.location_label}</li>}
            {o.address_details && <li className="rounded-xl bg-primary-50 p-2">Adresse précise : {o.address_details}</li>}
            {o.application_deadline && <li className="text-muted">Candidatures jusqu’au {formatDate(o.application_deadline)}</li>}
          </ul>
          <ApplyPanel offer={o} />
          <p className="text-xs text-muted">Artimets ne gère aucun paiement : les modalités se règlent avec le recruteur.</p>
        </Card>
      </aside>
    </Container>
  )
}
