import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BadgeCheck, BriefcasePlus, Search, Users } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { ConfirmDialog } from '../../../components/common/ConfirmDialog'
import { EmptyState, ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Pagination } from '../../../components/common/Pagination'
import { ReputationLine } from '../../../components/common/Rating'
import { Badge } from '../../../components/ui/Badge'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { Checkbox, Field, FormAlert, SelectInput, TextArea, TextInput } from '../../../components/ui/Form'
import { AttachmentLink } from '../../../components/common/AuthFile'
import { paths } from '../../../routes/paths'
import type { ManagedOpportunity, RecruiterApplication } from '../../../types/jobs'
import { errorMessage } from '../../../utils/errors'
import { formatDate } from '../../../utils/format'
import { useRegions } from '../../referentials/api'
import { links } from '../../services/links'
import { jobsApi, useManagedOffer } from '../api'
import { ApplicationStatusBadge, OfferCard, OfferStatusBadge } from '../components/OfferCard'
import { AVAILABILITY, INTERVIEW_MODES, OFFER_STATUS } from '../labels'
import { jobLinks } from '../links'
import { InterviewCard } from './CandidatePages'

export function StatsGrid({ stats }: { stats: { label: string; value: number }[] }) {
  return (
    <ul className="grid grid-cols-2 gap-3 md:grid-cols-4">
      {stats.map((stat) => (
        <li key={stat.label} className="rounded-2xl border border-line bg-white p-4">
          <p className="text-2xl font-bold text-primary-900">{stat.value}</p>
          <p className="text-sm text-muted">{stat.label}</p>
        </li>
      ))}
    </ul>
  )
}

export function RecruiterDashboardPage() {
  const stats = useQuery({ queryKey: ['jobs', 'stats'], queryFn: jobsApi.stats })
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const offers = useQuery({ queryKey: ['jobs', 'mine', status, page], queryFn: () => jobsApi.mine({ status, page }) })
  return (
    <Container className="space-y-6 py-8">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-sm font-medium text-accent-700">Espace recruteur</p>
          <h1 className="text-2xl font-bold text-primary-900">Mes offres et missions</h1>
        </div>
        <div className="flex flex-wrap gap-2">
          <ButtonLink to={paths.recruiterNewOffer}><BriefcasePlus aria-hidden="true" className="size-4" />Publier</ButtonLink>
          <ButtonLink to={paths.recruiterProfessionals} variant="secondary"><Search aria-hidden="true" className="size-4" />Professionnels disponibles</ButtonLink>
        </div>
      </div>
      {stats.data && (
        <StatsGrid
          stats={[
            { label: 'Offres publiées', value: stats.data.published_offers },
            { label: 'Candidatures reçues', value: stats.data.applications },
            { label: 'En attente d’examen', value: stats.data.pending_applications },
            { label: 'Présélectionnés', value: stats.data.shortlisted },
            { label: 'Acceptés', value: stats.data.accepted },
            { label: 'Entretiens à venir', value: stats.data.upcoming_interviews },
            { label: 'Offres pourvues', value: stats.data.filled_offers },
            { label: 'Offres au total', value: stats.data.total_offers },
          ]}
        />
      )}
      <div className="max-w-xs">
        <Field label="Filtrer par statut">
          {({ inputId }) => (
            <SelectInput id={inputId} value={status} onChange={(e) => { setStatus(e.target.value); setPage(1) }}>
              <option value="">Tous</option>
              {Object.entries(OFFER_STATUS).map(([value, item]) => <option key={value} value={value}>{item.label}</option>)}
            </SelectInput>
          )}
        </Field>
      </div>
      {offers.isPending && <LoadingState />}
      {offers.isError && <ErrorState error={offers.error} onRetry={() => offers.refetch()} />}
      {offers.data?.count === 0 && (
        <EmptyState icon={Users} title="Aucune offre" action={<ButtonLink to={paths.recruiterNewOffer}>Publier ma première offre</ButtonLink>}>
          Publiez une offre d’emploi (rôle recruteur) ou une mission ponctuelle.
        </EmptyState>
      )}
      <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {offers.data?.results.map((offer) => (
          <li key={offer.id}>
            <OfferCard
              offer={offer}
              to={jobLinks.manage(offer.id)}
              showStatus
              footer={<span className="text-sm text-muted">{offer.applications_total} candidature(s){offer.pending_total ? ` · ${offer.pending_total} à examiner` : ''}</span>}
            />
          </li>
        ))}
      </ul>
      {offers.data && <Pagination page={page} count={offers.data.count} onChange={setPage} />}
    </Container>
  )
}

// --------------------------------------------------------------------------
// Gestion d'une offre : candidatures et entretiens
// --------------------------------------------------------------------------
const DECISIONS: Record<string, string> = { review: 'Examiner', shortlist: 'Présélectionner', accept: 'Accepter', reject: 'Refuser' }

function InterviewDialog({ application, onClose }: { application: RecruiterApplication; onClose: () => void }) {
  const queryClient = useQueryClient()
  const [date, setDate] = useState('')
  const [time, setTime] = useState('')
  const [mode, setMode] = useState('IN_PERSON')
  const [place, setPlace] = useState('')
  const [message, setMessage] = useState('')
  const propose = useMutation({
    mutationFn: () =>
      jobsApi.proposeInterview({
        application: application.id,
        scheduled_at: new Date(`${date}T${time}`).toISOString(),
        duration_minutes: null,
        mode,
        location_or_link: place,
        message,
      }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['jobs'] })
      onClose()
    },
  })
  return (
    <ConfirmDialog open title={`Proposer un entretien à ${application.applicant.name}`} confirmLabel="Envoyer la proposition" busy={propose.isPending} onCancel={onClose} onConfirm={() => date && time && propose.mutate()}>
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Date">{({ inputId }) => <TextInput id={inputId} type="date" value={date} onChange={(e) => setDate(e.target.value)} />}</Field>
        <Field label="Heure">{({ inputId }) => <TextInput id={inputId} type="time" value={time} onChange={(e) => setTime(e.target.value)} />}</Field>
      </div>
      <Field label="Modalité">
        {({ inputId }) => <SelectInput id={inputId} value={mode} onChange={(e) => setMode(e.target.value)}>{INTERVIEW_MODES.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}</SelectInput>}
      </Field>
      {mode !== 'PHONE' && <Field label={mode === 'ONLINE' ? 'Lien de la réunion' : 'Lieu'}>{({ inputId }) => <TextInput id={inputId} value={place} maxLength={255} onChange={(e) => setPlace(e.target.value)} />}</Field>}
      <Field label="Message complémentaire" optional>{({ inputId }) => <TextArea id={inputId} rows={2} maxLength={500} value={message} onChange={(e) => setMessage(e.target.value)} />}</Field>
      {propose.isError && <FormAlert tone="error">{errorMessage(propose.error)}</FormAlert>}
    </ConfirmDialog>
  )
}

function ApplicantCard({ application }: { application: RecruiterApplication }) {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [note, setNote] = useState(application.recruiter_note)
  const [rejecting, setRejecting] = useState(false)
  const [reason, setReason] = useState('')
  const [interview, setInterview] = useState(false)
  const refresh = () => queryClient.invalidateQueries({ queryKey: ['jobs'] })
  const decide = useMutation({
    mutationFn: ({ action, text }: { action: string; text?: string }) => jobsApi.applicationAction(application.id, action, text ?? ''),
    onSuccess: async () => {
      setRejecting(false)
      await refresh()
    },
  })
  const saveNote = useMutation({ mutationFn: () => jobsApi.setNote(application.id, note), onSuccess: refresh })
  const talk = useMutation({ mutationFn: () => jobsApi.startConversation(application.id), onSuccess: (c) => navigate(links.conversation(c.id)) })
  const profile = application.applicant.profile
  const error = decide.error ?? saveNote.error ?? talk.error

  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="font-semibold text-primary-900">{application.applicant.name}</h3>
          {application.applicant.phone_number && <p className="text-sm text-muted">{application.applicant.phone_number}</p>}
        </div>
        <ApplicationStatusBadge status={application.status} />
      </div>
      {profile ? (
        <div className="space-y-1 rounded-xl bg-sand-50 p-3 text-sm">
          <p><strong>{profile.title}</strong>{profile.location ? ` · ${profile.location}` : ''}</p>
          <p className="text-muted">Disponibilité : {profile.availability}</p>
          <ReputationLine reputation={profile.reputation} />
          <Link to={`/professionnels/${profile.slug}`} className="font-medium text-primary-800 hover:underline">Voir le profil, le portfolio et les avis</Link>
        </div>
      ) : (
        <p className="text-sm text-muted">Ce candidat n’a pas de profil professionnel publié.</p>
      )}
      {application.message && <p className="whitespace-pre-line text-sm"><strong>Motivation :</strong> {application.message}</p>}
      {application.has_cv && <AttachmentLink path={`/job-applications/${application.id}/cv/`} name={application.cv_name || 'cv.pdf'} />}
      <p className="text-xs text-muted">Reçue le {formatDate(application.created_at)}</p>
      {application.interviews.filter((i) => i.status !== 'CANCELLED').map((item) => <InterviewCard key={item.id} interview={item} perspective="recruiter" />)}
      {error && <FormAlert tone="error">{errorMessage(error)}</FormAlert>}
      <div className="flex flex-wrap gap-2">
        {['review', 'shortlist', 'accept', 'reject'].filter((a) => application.allowed_actions.includes(a)).map((action) => (
          <Button key={action} variant={action === 'accept' ? 'primary' : 'secondary'} disabled={decide.isPending} onClick={() => (action === 'reject' ? setRejecting(true) : decide.mutate({ action }))}>
            {DECISIONS[action]}
          </Button>
        ))}
        {application.allowed_actions.includes('interview') && <Button variant="secondary" onClick={() => setInterview(true)}>Proposer un entretien</Button>}
        {application.status !== 'WITHDRAWN' && <Button variant="ghost" disabled={talk.isPending} onClick={() => talk.mutate()}>Écrire au candidat</Button>}
      </div>
      <div className="space-y-2">
        <Field label="Note interne (jamais visible du candidat)">{({ inputId }) => <TextArea id={inputId} rows={2} maxLength={2000} value={note} onChange={(e) => setNote(e.target.value)} />}</Field>
        <Button variant="secondary" disabled={saveNote.isPending} onClick={() => saveNote.mutate()}>Enregistrer la note</Button>
      </div>
      {interview && <InterviewDialog application={application} onClose={() => setInterview(false)} />}
      <ConfirmDialog open={rejecting} title="Refuser cette candidature ?" confirmLabel="Refuser" danger busy={decide.isPending} onCancel={() => setRejecting(false)} onConfirm={() => decide.mutate({ action: 'reject', text: reason })}>
        <Field label="Message au candidat" optional>{({ inputId }) => <TextArea id={inputId} rows={2} maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} />}</Field>
      </ConfirmDialog>
    </Card>
  )
}

const OFFER_ACTIONS: Record<string, { label: string; confirm?: string }> = {
  publish: { label: 'Publier' },
  suspend: { label: 'Suspendre', confirm: 'L’offre sera retirée du catalogue ; vous pourrez la remettre en ligne.' },
  resume: { label: 'Remettre en ligne' },
  fill: { label: 'Marquer comme pourvue', confirm: 'L’offre ne recevra plus de candidatures.' },
  cancel: { label: 'Clôturer l’offre', confirm: 'Les candidats en cours seront prévenus. Cette action est définitive.' },
  archive: { label: 'Archiver', confirm: 'L’offre sera archivée.' },
  delete: { label: 'Supprimer le brouillon', confirm: 'Le brouillon sera supprimé définitivement.' },
}
const ACTION_ORDER = ['publish', 'resume', 'suspend', 'fill', 'cancel', 'archive', 'delete']

export function OfferManagePage() {
  const { id } = useParams()
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const offer = useManagedOffer(id)
  const [tab, setTab] = useState<'applications' | 'interviews'>('applications')
  const [status, setStatus] = useState('')
  const [text, setText] = useState('')
  const [confirm, setConfirm] = useState<string | null>(null)
  const [reason, setReason] = useState('')
  const [notice, setNotice] = useState<string | null>(null)
  const applications = useQuery({ queryKey: ['jobs', 'offer-applications', id, status, text], queryFn: () => jobsApi.applications(id as string, { status, q: text }), enabled: Boolean(id) })
  const interviews = useQuery({ queryKey: ['jobs', 'interviews', 'recruiter', id], queryFn: () => jobsApi.interviews('recruiter'), enabled: tab === 'interviews' })
  const act = useMutation({
    mutationFn: async (action: string) => (action === 'delete' ? jobsApi.remove(id as string) : jobsApi.action(id as string, action as 'publish', action === 'cancel' ? { reason } : {})),
    onSuccess: async (_d, action) => {
      setConfirm(null)
      setReason('')
      await queryClient.invalidateQueries({ queryKey: ['jobs'] })
      if (action === 'delete') navigate(paths.recruiterSpace)
      else setNotice('Action effectuée.')
    },
  })

  if (offer.isPending) return <LoadingState label="Chargement de l’offre…" />
  if (offer.isError) {
    return <Container className="max-w-3xl space-y-4 py-8"><ErrorState error={offer.error} onRetry={() => offer.refetch()} /><ButtonLink to={paths.recruiterSpace} variant="secondary">Retour à mes offres</ButtonLink></Container>
  }
  const o: ManagedOpportunity = offer.data
  const actions = ACTION_ORDER.filter((name) => o.allowed_actions.includes(name))
  const errors = Object.values(o.publication_errors).flat()
  const mine = (interviews.data?.results ?? []).filter((i) => i.context.opportunity_id === o.id)

  return (
    <Container className="max-w-4xl space-y-6 py-8">
      <div>
        <ButtonLink to={paths.recruiterSpace} variant="ghost" className="-ml-3">← Mes offres</ButtonLink>
        <h1 className="text-2xl font-bold text-primary-900">{o.title}</h1>
        <p className="mt-1 flex flex-wrap items-center gap-2 text-sm text-muted"><OfferStatusBadge status={o.status} />{o.type_label} · {o.applications_total} candidature(s)</p>
      </div>
      {notice && <FormAlert tone="success">{notice}</FormAlert>}
      {act.isError && <FormAlert tone="error">{errorMessage(act.error)}</FormAlert>}
      {o.status === 'PENDING_REVIEW' && <FormAlert tone="info">En attente de validation par l’équipe Artimets.</FormAlert>}
      {o.status_note && <FormAlert tone="info">Note : {o.status_note}</FormAlert>}
      {errors.length > 0 && <FormAlert tone="info">Pour publier, complétez :<ul className="mt-1 list-disc pl-5">{errors.map((e) => <li key={e}>{e}</li>)}</ul></FormAlert>}
      <Card className="flex flex-wrap gap-2">
        {o.allowed_actions.includes('edit') && <ButtonLink to={jobLinks.edit(o.id)} variant="secondary">Modifier</ButtonLink>}
        {['PUBLISHED', 'FILLED', 'EXPIRED'].includes(o.status) && <ButtonLink to={jobLinks.detail(o)} variant="secondary">Voir l’annonce publique</ButtonLink>}
        {actions.map((name) => (
          <Button key={name} variant={name === 'publish' ? 'primary' : 'secondary'} disabled={act.isPending} onClick={() => (OFFER_ACTIONS[name].confirm ? setConfirm(name) : act.mutate(name))}>{OFFER_ACTIONS[name].label}</Button>
        ))}
      </Card>

      <div role="tablist" aria-label="Gestion de l’offre" className="flex gap-1 border-b border-line">
        {([['applications', 'Candidatures'], ['interviews', 'Entretiens']] as const).map(([key, label]) => (
          <button key={key} type="button" role="tab" aria-selected={tab === key} onClick={() => setTab(key)} className={`min-h-11 border-b-2 px-4 text-sm font-medium ${tab === key ? 'border-primary-700 text-primary-800' : 'border-transparent text-muted hover:text-ink'}`}>{label}</button>
        ))}
      </div>
      {tab === 'applications' && (
        <div className="space-y-4" role="tabpanel">
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Rechercher un candidat">{({ inputId }) => <TextInput id={inputId} type="search" value={text} onChange={(e) => setText(e.target.value)} />}</Field>
            <Field label="Statut">
              {({ inputId }) => (
                <SelectInput id={inputId} value={status} onChange={(e) => setStatus(e.target.value)}>
                  <option value="">Tous</option>
                  <option value="SENT">Envoyées</option><option value="UNDER_REVIEW">En cours d’examen</option><option value="SHORTLISTED">Présélectionnées</option>
                  <option value="INTERVIEW_PROPOSED">Entretien proposé</option><option value="ACCEPTED">Acceptées</option><option value="REJECTED">Refusées</option><option value="WITHDRAWN">Retirées</option>
                </SelectInput>
              )}
            </Field>
          </div>
          {applications.isPending && <LoadingState />}
          {applications.isError && <ErrorState error={applications.error} onRetry={() => applications.refetch()} />}
          {applications.data?.length === 0 && <EmptyState icon={Users} title="Aucune candidature">Les candidatures reçues apparaîtront ici.</EmptyState>}
          <ul className="space-y-3">{applications.data?.map((application) => <li key={application.id}><ApplicantCard application={application} /></li>)}</ul>
        </div>
      )}
      {tab === 'interviews' && (
        <div className="space-y-3" role="tabpanel">
          {interviews.isPending && <LoadingState />}
          {interviews.data && mine.length === 0 && <EmptyState icon={Users} title="Aucun entretien">Proposez un entretien depuis la fiche d’un candidat.</EmptyState>}
          {mine.map((interview) => <InterviewCard key={interview.id} interview={interview} perspective="recruiter" />)}
        </div>
      )}
      <ConfirmDialog open={confirm !== null} title={confirm ? `${OFFER_ACTIONS[confirm].label} ?` : ''} confirmLabel={confirm ? OFFER_ACTIONS[confirm].label : ''} danger={confirm === 'cancel' || confirm === 'delete'} busy={act.isPending} onCancel={() => setConfirm(null)} onConfirm={() => confirm && act.mutate(confirm)}>
        <p>{confirm ? OFFER_ACTIONS[confirm].confirm : ''}</p>
        {confirm === 'cancel' && <Field label="Motif (communiqué aux candidats)" optional>{({ inputId }) => <TextArea id={inputId} rows={2} maxLength={255} value={reason} onChange={(e) => setReason(e.target.value)} />}</Field>}
      </ConfirmDialog>
    </Container>
  )
}

// --------------------------------------------------------------------------
// Professionnels disponibles (recruteurs)
// --------------------------------------------------------------------------
export function ProfessionalsSearchPage() {
  const regions = useRegions()
  const [q, setQ] = useState('')
  const [availability, setAvailability] = useState<string[]>(['AVAILABLE'])
  const [region, setRegion] = useState('')
  const [page, setPage] = useState(1)
  const results = useQuery({
    queryKey: ['jobs', 'professionals', q, availability, region, page],
    queryFn: () => jobsApi.professionals({ q, availability: availability.join(','), region, page }),
    retry: false,
  })
  return (
    <Container className="max-w-4xl space-y-6 py-8">
      <div>
        <ButtonLink to={paths.recruiterSpace} variant="ghost" className="-ml-3">← Espace recruteur</ButtonLink>
        <h1 className="text-2xl font-bold text-primary-900">Professionnels disponibles</h1>
        <p className="text-sm text-muted">Seules les informations publiques des profils publiés sont affichées.</p>
      </div>
      <Card className="space-y-3">
        <Field label="Rechercher">{({ inputId }) => <TextInput id={inputId} type="search" value={q} placeholder="Métier, intitulé…" onChange={(e) => { setQ(e.target.value); setPage(1) }} />}</Field>
        <fieldset className="space-y-1">
          <legend className="text-sm font-medium">Disponibilité</legend>
          <div className="grid gap-x-4 sm:grid-cols-2">
            {AVAILABILITY.filter((item) => ['AVAILABLE', 'FROM_DATE', 'PART_TIME', 'MISSIONS_ONLY'].includes(item.value)).map((item) => (
              <Checkbox key={item.value} label={item.label} checked={availability.includes(item.value)} onChange={(e) => { setAvailability(e.target.checked ? [...availability, item.value] : availability.filter((v) => v !== item.value)); setPage(1) }} />
            ))}
          </div>
        </fieldset>
        <Field label="Région">
          {({ inputId }) => <SelectInput id={inputId} value={region} onChange={(e) => { setRegion(e.target.value); setPage(1) }}><option value="">Toutes</option>{regions.data?.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}</SelectInput>}
        </Field>
      </Card>
      {results.isPending && <LoadingState />}
      {results.isError && <ErrorState error={results.error} onRetry={() => results.refetch()} />}
      {results.data?.count === 0 && <EmptyState icon={Search} title="Aucun professionnel ne correspond">Élargissez les critères de disponibilité.</EmptyState>}
      <ul className="grid gap-3 sm:grid-cols-2">
        {results.data?.results.map((pro) => (
          <li key={pro.slug}>
            <Card className="space-y-1">
              <h2 className="font-semibold text-primary-900"><Link to={`/professionnels/${pro.slug}`} className="hover:underline">{pro.name}</Link></h2>
              <p className="text-sm">{pro.title || pro.profession}</p>
              <p className="text-sm text-muted">{pro.location}</p>
              <Badge tone="success" icon={<BadgeCheck aria-hidden="true" className="size-3.5" />}>{pro.availability.label}{pro.availability.available_from ? ` · ${formatDate(pro.availability.available_from)}` : ''}</Badge>
              <ReputationLine reputation={pro.reputation} />
            </Card>
          </li>
        ))}
      </ul>
      {results.data && <Pagination page={page} count={results.data.count} onChange={setPage} />}
    </Container>
  )
}
