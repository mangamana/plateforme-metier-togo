import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarClock, ClipboardList, MessageSquare } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { ConfirmDialog } from '../../../components/common/ConfirmDialog'
import { EmptyState, ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Pagination } from '../../../components/common/Pagination'
import { Badge } from '../../../components/ui/Badge'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { Field, FormAlert, SelectInput, TextArea, TextInput } from '../../../components/ui/Form'
import { paths } from '../../../routes/paths'
import type { Interview } from '../../../types/jobs'
import { errorMessage } from '../../../utils/errors'
import { formatDate } from '../../../utils/format'
import { formatDateTime } from '../../services/labels'
import { links } from '../../services/links'
import { jobsApi } from '../api'
import { ApplicationStatusBadge } from '../components/OfferCard'
import { AVAILABILITY, APPLICATION_STATUS, INTERVIEW_STATUS } from '../labels'

function InterviewCard({ interview, perspective }: { interview: Interview; perspective: 'candidate' | 'recruiter' }) {
  const queryClient = useQueryClient()
  const [change, setChange] = useState(false)
  const [message, setMessage] = useState('')
  const refresh = () => queryClient.invalidateQueries({ queryKey: ['jobs'] })
  const respond = useMutation({
    mutationFn: ({ action, text }: { action: 'accept' | 'decline' | 'change'; text?: string }) => jobsApi.respondInterview(interview.id, action, text),
    onSuccess: async () => {
      setChange(false)
      setMessage('')
      await refresh()
    },
  })
  const cancel = useMutation({ mutationFn: () => jobsApi.cancelInterview(interview.id), onSuccess: refresh })
  const { label, tone } = INTERVIEW_STATUS[interview.status]
  const error = respond.error ?? cancel.error
  return (
    <Card className="space-y-2">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="font-semibold text-primary-900">{formatDateTime(interview.scheduled_at)}{interview.duration_minutes ? ` · ${interview.duration_minutes} min` : ''}</p>
          <p className="text-sm text-muted">{interview.context.opportunity_title}{perspective === 'recruiter' ? ` · ${interview.context.candidate}` : ''}</p>
        </div>
        <Badge tone={tone}>{label}</Badge>
      </div>
      <p className="text-sm">{interview.mode_label}{interview.location_or_link ? ` — ${interview.location_or_link}` : ''}</p>
      {interview.message && <p className="text-sm text-muted">Message du recruteur : {interview.message}</p>}
      {interview.candidate_message && <p className="text-sm text-muted">Réponse du candidat : {interview.candidate_message}</p>}
      {error && <FormAlert tone="error">{errorMessage(error)}</FormAlert>}
      <div className="flex flex-wrap gap-2">
        {interview.allowed_actions.includes('accept') && <Button disabled={respond.isPending} onClick={() => respond.mutate({ action: 'accept' })}>Accepter</Button>}
        {interview.allowed_actions.includes('change') && <Button variant="secondary" onClick={() => setChange(true)}>Demander une modification</Button>}
        {interview.allowed_actions.includes('decline') && <Button variant="secondary" disabled={respond.isPending} onClick={() => respond.mutate({ action: 'decline' })}>Refuser</Button>}
        {interview.allowed_actions.includes('cancel') && <Button variant="secondary" disabled={cancel.isPending} onClick={() => cancel.mutate()}>Annuler l’entretien</Button>}
      </div>
      <ConfirmDialog open={change} title="Demander une modification" confirmLabel="Envoyer" busy={respond.isPending} onCancel={() => setChange(false)} onConfirm={() => message.trim() && respond.mutate({ action: 'change', text: message.trim() })}>
        <Field label="Que souhaitez-vous modifier ? (date, heure, lieu…)">
          {({ inputId }) => <TextArea id={inputId} rows={3} maxLength={500} value={message} onChange={(e) => setMessage(e.target.value)} />}
        </Field>
      </ConfirmDialog>
    </Card>
  )
}

export { InterviewCard }

export function CandidateDashboardPage() {
  const applications = useQuery({ queryKey: ['jobs', 'my-applications', 'all'], queryFn: () => jobsApi.myApplications(undefined, { page_size: 50 }) })
  const missions = useQuery({ queryKey: ['jobs', 'my-applications', 'missions'], queryFn: () => jobsApi.myApplications('MISSION', { page_size: 50 }) })
  const interviews = useQuery({ queryKey: ['jobs', 'interviews', 'candidate'], queryFn: () => jobsApi.interviews('candidate') })
  const availability = useQuery({ queryKey: ['jobs', 'availability'], queryFn: jobsApi.availability, retry: false })
  const count = (status: string) => (applications.data?.results ?? []).filter((a) => a.status === status).length
  const upcoming = (interviews.data?.results ?? []).filter((i) => ['PROPOSED', 'ACCEPTED'].includes(i.status))
  const label = AVAILABILITY.find((item) => item.value === availability.data?.availability_status)?.label

  return (
    <Container className="max-w-4xl space-y-6 py-8">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-sm font-medium text-accent-700">Espace candidat</p>
          <h1 className="text-2xl font-bold text-primary-900">Mes recherches d’emploi</h1>
        </div>
        <div className="flex flex-wrap gap-2">
          <ButtonLink to={paths.jobs}>Voir les emplois</ButtonLink>
          <ButtonLink to={paths.missions} variant="secondary">Voir les missions</ButtonLink>
        </div>
      </div>
      {applications.isError && <ErrorState error={applications.error} onRetry={() => applications.refetch()} />}
      <ul className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {[
          { label: 'Candidatures (emplois et missions)', value: applications.data?.count ?? 0 },
          { label: 'En cours d’examen', value: count('SENT') + count('UNDER_REVIEW') },
          { label: 'Présélectionnées ou entretien', value: count('SHORTLISTED') + count('INTERVIEW_PROPOSED') },
          { label: 'Acceptées', value: count('ACCEPTED') },
        ].map((stat) => (
          <li key={stat.label} className="rounded-2xl border border-line bg-white p-4">
            <p className="text-2xl font-bold text-primary-900">{stat.value}</p>
            <p className="text-sm text-muted">{stat.label}</p>
          </li>
        ))}
      </ul>
      <Card className="space-y-2">
        <h2 className="text-lg font-semibold text-primary-900">Ma disponibilité</h2>
        {availability.isError ? (
          <p className="text-sm text-muted">Créez et publiez votre profil professionnel pour indiquer votre disponibilité aux recruteurs.</p>
        ) : (
          <p className="text-sm">{label ?? '…'}{availability.data?.available_from ? ` (à partir du ${formatDate(availability.data.available_from)})` : ''}</p>
        )}
        <ButtonLink to={paths.candidateAvailability} variant="secondary">Gérer ma disponibilité</ButtonLink>
      </Card>
      <section aria-labelledby="next-interviews" className="space-y-3">
        <h2 id="next-interviews" className="text-lg font-semibold text-primary-900">Prochains entretiens</h2>
        {upcoming.length === 0 && <p className="text-sm text-muted">Aucun entretien prévu.</p>}
        {upcoming.slice(0, 3).map((interview) => <InterviewCard key={interview.id} interview={interview} perspective="candidate" />)}
        <ButtonLink to={paths.candidateInterviews} variant="ghost">Tous mes entretiens</ButtonLink>
      </section>
      <div className="flex flex-wrap gap-2">
        <ButtonLink to={paths.candidateApplications} variant="secondary">Mes candidatures ({applications.data?.count ?? 0})</ButtonLink>
        <ButtonLink to={paths.professionalSpace} variant="secondary">Mon profil professionnel</ButtonLink>
        {missions.data && missions.data.count > 0 && <span className="self-center text-sm text-muted">dont {missions.data.count} mission(s)</span>}
      </div>
    </Container>
  )
}

export function CandidateApplicationsPage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const [withdrawing, setWithdrawing] = useState<string | null>(null)
  const applications = useQuery({ queryKey: ['jobs', 'my-applications', status, page], queryFn: () => jobsApi.myApplications(undefined, { status, page }) })
  const withdraw = useMutation({
    mutationFn: (id: string) => jobsApi.applicationAction(id, 'withdraw'),
    onSuccess: async () => {
      setWithdrawing(null)
      await queryClient.invalidateQueries({ queryKey: ['jobs'] })
    },
  })
  const talk = useMutation({
    mutationFn: (id: string) => jobsApi.startConversation(id),
    onSuccess: (conversation) => navigate(links.conversation(conversation.id)),
  })

  return (
    <Container className="max-w-4xl space-y-6 py-8">
      <div>
        <ButtonLink to={paths.candidateSpace} variant="ghost" className="-ml-3">← Espace candidat</ButtonLink>
        <h1 className="text-2xl font-bold text-primary-900">Mes candidatures</h1>
        <p className="text-sm text-muted">Historique de toutes vos candidatures, emplois et missions.</p>
      </div>
      <div className="max-w-xs">
        <Field label="Filtrer par statut">
          {({ inputId }) => (
            <SelectInput id={inputId} value={status} onChange={(e) => { setStatus(e.target.value); setPage(1) }}>
              <option value="">Toutes</option>
              {Object.entries(APPLICATION_STATUS).map(([value, item]) => <option key={value} value={value}>{item.label}</option>)}
            </SelectInput>
          )}
        </Field>
      </div>
      {(withdraw.isError || talk.isError) && <FormAlert tone="error">{errorMessage(withdraw.error ?? talk.error)}</FormAlert>}
      {applications.isPending && <LoadingState />}
      {applications.isError && <ErrorState error={applications.error} onRetry={() => applications.refetch()} />}
      {applications.data?.count === 0 && (
        <EmptyState icon={ClipboardList} title="Aucune candidature" action={<ButtonLink to={paths.jobs}>Parcourir les offres</ButtonLink>}>
          Vos candidatures et leur état apparaîtront ici.
        </EmptyState>
      )}
      <ul className="space-y-3">
        {applications.data?.results.map((application) => (
          <li key={application.id}>
            <Card className="space-y-2">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <h2 className="font-semibold text-primary-900">
                  <Link to={application.opportunity.kind === 'MISSION' ? paths.missionDetail.replace(':id', application.opportunity.id) : paths.jobDetail.replace(':id', application.opportunity.id)} className="hover:underline">
                    {application.opportunity.title}
                  </Link>
                </h2>
                <ApplicationStatusBadge status={application.status} />
              </div>
              <p className="text-sm text-muted">{application.opportunity.type_label} · {application.opportunity.poster_name} · envoyée le {formatDate(application.created_at)}</p>
              {application.decision_message && <p className="text-sm">Message du recruteur : {application.decision_message}</p>}
              {application.interviews.filter((i) => i.status !== 'CANCELLED').map((interview) => (
                <InterviewCard key={interview.id} interview={interview} perspective="candidate" />
              ))}
              <div className="flex flex-wrap gap-2">
                {application.status !== 'WITHDRAWN' && (
                  <Button variant="ghost" disabled={talk.isPending} onClick={() => talk.mutate(application.id)}>
                    <MessageSquare aria-hidden="true" className="size-4" />Écrire au recruteur
                  </Button>
                )}
                {application.allowed_actions.includes('withdraw') && <Button variant="secondary" onClick={() => setWithdrawing(application.id)}>Retirer ma candidature</Button>}
              </div>
            </Card>
          </li>
        ))}
      </ul>
      {applications.data && <Pagination page={page} count={applications.data.count} onChange={setPage} />}
      <ConfirmDialog open={withdrawing !== null} title="Retirer votre candidature ?" confirmLabel="Retirer" danger busy={withdraw.isPending} onCancel={() => setWithdrawing(null)} onConfirm={() => withdrawing && withdraw.mutate(withdrawing)}>
        <p>Le recruteur sera prévenu et les entretiens en cours seront annulés. Vous pourrez postuler de nouveau tant que l’offre est ouverte.</p>
      </ConfirmDialog>
    </Container>
  )
}

export function CandidateInterviewsPage() {
  const interviews = useQuery({ queryKey: ['jobs', 'interviews', 'candidate'], queryFn: () => jobsApi.interviews('candidate') })
  return (
    <Container className="max-w-3xl space-y-6 py-8">
      <div>
        <ButtonLink to={paths.candidateSpace} variant="ghost" className="-ml-3">← Espace candidat</ButtonLink>
        <h1 className="text-2xl font-bold text-primary-900">Mes entretiens</h1>
        <p className="text-sm text-muted">Acceptez, refusez ou demandez une modification. Aucune visioconférence n’est intégrée : le recruteur indique le lieu ou le lien.</p>
      </div>
      {interviews.isPending && <LoadingState />}
      {interviews.isError && <ErrorState error={interviews.error} onRetry={() => interviews.refetch()} />}
      {interviews.data?.count === 0 && <EmptyState icon={CalendarClock} title="Aucun entretien">Les propositions d’entretien des recruteurs apparaîtront ici.</EmptyState>}
      <ul className="space-y-3">
        {interviews.data?.results.map((interview) => <li key={interview.id}><InterviewCard interview={interview} perspective="candidate" /></li>)}
      </ul>
    </Container>
  )
}

export function AvailabilityPage() {
  const queryClient = useQueryClient()
  const current = useQuery({ queryKey: ['jobs', 'availability'], queryFn: jobsApi.availability, retry: false })
  const [status, setStatus] = useState<string | null>(null)
  const [date, setDate] = useState<string | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const save = useMutation({
    mutationFn: () =>
      jobsApi.saveAvailability({
        availability_status: status ?? current.data?.availability_status ?? 'AVAILABLE',
        availability_message: message ?? current.data?.availability_message ?? '',
        available_from: (status ?? current.data?.availability_status) === 'FROM_DATE' ? (date ?? current.data?.available_from ?? null) : null,
      }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['jobs'] }),
  })
  const value = status ?? current.data?.availability_status ?? 'AVAILABLE'

  return (
    <Container className="max-w-xl space-y-6 py-8">
      <div>
        <ButtonLink to={paths.candidateSpace} variant="ghost" className="-ml-3">← Espace candidat</ButtonLink>
        <h1 className="text-2xl font-bold text-primary-900">Ma disponibilité</h1>
        <p className="text-sm text-muted">Les recruteurs peuvent filtrer les professionnels selon leur disponibilité. Seules les informations publiques de votre profil sont visibles.</p>
      </div>
      {current.isPending && <LoadingState />}
      {current.isError && (
        <FormAlert tone="info">
          Pour indiquer votre disponibilité, créez d’abord votre profil professionnel.{' '}
          <Link to={paths.professionalSpace} className="font-semibold underline">Mon espace professionnel</Link>
        </FormAlert>
      )}
      {current.data && (
        <Card>
          <form className="space-y-4" onSubmit={(event) => { event.preventDefault(); save.mutate() }}>
            <Field label="Mon statut">
              {({ inputId }) => (
                <SelectInput id={inputId} value={value} onChange={(e) => setStatus(e.target.value)}>
                  {AVAILABILITY.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
                </SelectInput>
              )}
            </Field>
            {value === 'FROM_DATE' && (
              <Field label="Disponible à partir du">
                {({ inputId }) => <TextInput id={inputId} type="date" value={date ?? current.data.available_from ?? ''} onChange={(e) => setDate(e.target.value)} />}
              </Field>
            )}
            <Field label="Précisions" optional>
              {({ inputId }) => <TextInput id={inputId} maxLength={200} value={message ?? current.data.availability_message} onChange={(e) => setMessage(e.target.value)} />}
            </Field>
            {save.isError && <FormAlert tone="error">{errorMessage(save.error)}</FormAlert>}
            {save.isSuccess && <FormAlert tone="success">Disponibilité enregistrée.</FormAlert>}
            <Button type="submit" disabled={save.isPending}>{save.isPending ? 'Enregistrement…' : 'Enregistrer'}</Button>
          </form>
        </Card>
      )}
    </Container>
  )
}
