import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ClipboardCheck, Flag } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'
import { EmptyState, ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Pagination } from '../../../components/common/Pagination'
import { Badge } from '../../../components/ui/Badge'
import { Button } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Field, FormAlert, SelectInput, TextArea, TextInput } from '../../../components/ui/Form'
import type { AdminReport, ModerationItem } from '../../../types/admin'
import { errorMessage } from '../../../utils/errors'
import { adminApi } from '../api'
import { PageHeader, ReasonDialog } from '../AdminKit'
import { when } from '../when'

const PRIORITY_TONE = { URGENT: 'danger', HIGH: 'warning', NORMAL: 'primary', LOW: 'neutral' } as const
const PRIORITY_LABEL = { URGENT: 'Urgente', HIGH: 'Haute', NORMAL: 'Normale', LOW: 'Basse' } as const
const ACTION_LABEL: Record<string, string> = { approve: 'Approuver', refuse: 'Refuser', hide: 'Masquer / suspendre', restore: 'Rétablir' }
const NEEDS_REASON = new Set(['refuse', 'hide'])

export function ModerationPage() {
  const queryClient = useQueryClient()
  const [type, setType] = useState('')
  const [priority, setPriority] = useState('')
  const [page, setPage] = useState(1)
  const [pending, setPending] = useState<{ item: ModerationItem; action: string } | null>(null)
  const [history, setHistory] = useState<ModerationItem | null>(null)
  const queue = useQuery({ queryKey: ['admin', 'moderation', type, priority, page], queryFn: () => adminApi.moderation({ type, priority, page }) })
  const hist = useQuery({ queryKey: ['admin', 'moderation-history', history?.type, history?.id], queryFn: () => adminApi.moderationHistory(history!.type, history!.id), enabled: history !== null })
  const run = useMutation({
    mutationFn: ({ item, action, reason }: { item: ModerationItem; action: string; reason: string }) => adminApi.moderate(item.type, item.id, action, reason),
    onSuccess: async () => {
      setPending(null)
      await queryClient.invalidateQueries({ queryKey: ['admin'] })
    },
  })
  return (
    <div className="space-y-5">
      <PageHeader title="Modération" subtitle="File unique : contenus en attente de validation et contenus signalés, classés par priorité. Chaque décision est journalisée et notifiée." />
      <Card className="grid gap-3 sm:grid-cols-2">
        <Field label="Type de contenu">
          {({ inputId }) => (
            <SelectInput id={inputId} value={type} onChange={(e) => { setType(e.target.value); setPage(1) }}>
              <option value="">Tous</option><option value="training">Formations</option><option value="opportunity">Offres et missions</option><option value="service_request">Demandes de services</option><option value="profile">Profils</option><option value="review">Avis</option>
            </SelectInput>
          )}
        </Field>
        <Field label="Priorité">
          {({ inputId }) => (
            <SelectInput id={inputId} value={priority} onChange={(e) => { setPriority(e.target.value); setPage(1) }}>
              <option value="">Toutes</option><option value="URGENT">Urgente</option><option value="HIGH">Haute</option><option value="NORMAL">Normale</option>
            </SelectInput>
          )}
        </Field>
      </Card>
      {queue.isPending && <LoadingState />}
      {queue.isError && <ErrorState error={queue.error} onRetry={() => queue.refetch()} />}
      {queue.data?.count === 0 && <EmptyState icon={ClipboardCheck} title="File vide">Aucun contenu en attente de modération.</EmptyState>}
      <ul className="space-y-3">
        {queue.data?.results.map((item) => (
          <li key={`${item.type}-${item.id}`}>
            <Card className="space-y-2">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <h2 className="font-semibold text-primary-900">{item.title}</h2>
                  <p className="text-sm text-muted">{item.type_label} · statut : {item.status} · {item.reason === 'PENDING_REVIEW' ? 'en attente de validation' : `${item.reports} signalement(s)`}</p>
                </div>
                <Badge tone={PRIORITY_TONE[item.priority]}>Priorité {PRIORITY_LABEL[item.priority].toLowerCase()}</Badge>
              </div>
              <div className="flex flex-wrap gap-2">
                {item.actions.map((action) => (
                  <Button key={action} variant={action === 'approve' ? 'primary' : 'secondary'} disabled={run.isPending} onClick={() => (NEEDS_REASON.has(action) ? setPending({ item, action }) : run.mutate({ item, action, reason: '' }))}>
                    {ACTION_LABEL[action]}
                  </Button>
                ))}
                <Button variant="ghost" onClick={() => setHistory(item)}>Historique</Button>
              </div>
            </Card>
          </li>
        ))}
      </ul>
      {run.isError && !pending && <FormAlert tone="error">{errorMessage(run.error)}</FormAlert>}
      {queue.data && <Pagination page={page} count={queue.data.count} onChange={setPage} />}
      {history && (
        <Card className="space-y-2">
          <div className="flex items-center justify-between"><h2 className="font-semibold">Historique : {history.title}</h2><Button variant="ghost" onClick={() => setHistory(null)}>Fermer</Button></div>
          {hist.isPending && <LoadingState />}
          {hist.data?.length === 0 && <p className="text-sm text-muted">Aucune décision enregistrée.</p>}
          <ul className="space-y-1 text-sm">{hist.data?.map((entry) => <li key={entry.id}>{when(entry.created_at)} — <strong>{entry.action}</strong> par {entry.actor ?? 'système'}{typeof entry.details.reason === 'string' && entry.details.reason ? ` : ${entry.details.reason}` : ''}</li>)}</ul>
        </Card>
      )}
      {pending && (
        <ReasonDialog
          title={`${ACTION_LABEL[pending.action]} : ${pending.item.title}`}
          confirmLabel={ACTION_LABEL[pending.action]}
          danger
          busy={run.isPending}
          error={run.isError ? errorMessage(run.error) : null}
          description={<p>Le propriétaire du contenu sera prévenu. Le motif est conservé dans le journal d’audit.</p>}
          onCancel={() => setPending(null)}
          onConfirm={(reason) => run.mutate({ item: pending.item, action: pending.action, reason })}
        />
      )}
    </div>
  )
}

function ReportCard({ report }: { report: AdminReport }) {
  const queryClient = useQueryClient()
  const [status, setStatus] = useState(report.status)
  const [decision, setDecision] = useState(report.decision)
  const [comment, setComment] = useState(report.internal_comment)
  const save = useMutation({
    mutationFn: (assign: boolean) => adminApi.handleReport(report.source, report.id, { status, decision, internal_comment: comment, assign_to_me: assign }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['admin'] }),
  })
  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="font-semibold text-primary-900">{report.category_label} — {report.target_label}</h2>
          <p className="text-sm text-muted">Signalé par {report.reporter} le {when(report.created_at)} · source : {report.source}{report.assigned_to ? ` · pris en charge par ${report.assigned_to}` : ''}</p>
        </div>
        <Badge tone={PRIORITY_TONE[report.priority]}>Priorité {PRIORITY_LABEL[report.priority].toLowerCase()}</Badge>
      </div>
      {report.description && <p className="whitespace-pre-line text-sm">{report.description}</p>}
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Statut">
          {({ inputId }) => (
            <SelectInput id={inputId} value={status} onChange={(e) => setStatus(e.target.value)}>
              <option value="OPEN">À traiter</option><option value="IN_REVIEW">En cours d’examen</option><option value="RESOLVED">Traité</option><option value="DISMISSED">Classé sans suite</option>
            </SelectInput>
          )}
        </Field>
        <Field label="Décision" optional>{({ inputId }) => <TextInput id={inputId} maxLength={255} value={decision} onChange={(e) => setDecision(e.target.value)} />}</Field>
      </div>
      <Field label="Commentaire interne (jamais visible de l’auteur du signalement)" optional>{({ inputId }) => <TextArea id={inputId} rows={2} maxLength={1000} value={comment} onChange={(e) => setComment(e.target.value)} />}</Field>
      {save.isError && <FormAlert tone="error">{errorMessage(save.error)}</FormAlert>}
      <div className="flex flex-wrap gap-2">
        <Button disabled={save.isPending} onClick={() => save.mutate(false)}>Enregistrer</Button>
        <Button variant="secondary" disabled={save.isPending} onClick={() => save.mutate(true)}>Me l’attribuer</Button>
        {['training', 'opportunity', 'service_request', 'profile', 'review'].includes(report.target_type) && (
          <Link to="/admin-dashboard/moderation" className="inline-flex min-h-11 items-center px-3 text-sm font-medium text-primary-800 hover:underline">Modérer le contenu</Link>
        )}
      </div>
    </Card>
  )
}

export function ReportsPage() {
  const [status, setStatus] = useState('OPEN')
  const [source, setSource] = useState('')
  const [page, setPage] = useState(1)
  const reports = useQuery({ queryKey: ['admin', 'reports', status, source, page], queryFn: () => adminApi.reports({ status, source, page }) })
  return (
    <div className="space-y-5">
      <PageHeader title="Signalements" subtitle="Tous les signalements de la plateforme (profils, conversations, avis, formations, offres, demandes), avec leur traitement. Les signalements d’une personne ne sont jamais visibles des autres utilisateurs." />
      <Card className="grid gap-3 sm:grid-cols-2">
        <Field label="Statut">
          {({ inputId }) => (
            <SelectInput id={inputId} value={status} onChange={(e) => { setStatus(e.target.value); setPage(1) }}>
              <option value="OPEN">À traiter</option><option value="IN_REVIEW">En cours d’examen</option><option value="RESOLVED">Traités</option><option value="DISMISSED">Classés sans suite</option><option value="">Tous</option>
            </SelectInput>
          )}
        </Field>
        <Field label="Source">
          {({ inputId }) => (
            <SelectInput id={inputId} value={source} onChange={(e) => { setSource(e.target.value); setPage(1) }}>
              <option value="">Toutes</option><option value="content">Contenus (offres, demandes, organisations…)</option><option value="profile">Profils</option><option value="user">Conversations</option><option value="review">Avis</option><option value="training">Formations</option>
            </SelectInput>
          )}
        </Field>
      </Card>
      {reports.isPending && <LoadingState />}
      {reports.isError && <ErrorState error={reports.error} onRetry={() => reports.refetch()} />}
      {reports.data?.count === 0 && <EmptyState icon={Flag} title="Aucun signalement">Aucun signalement ne correspond aux filtres.</EmptyState>}
      <ul className="space-y-4">{reports.data?.results.map((report) => <li key={`${report.source}-${report.id}`}><ReportCard report={report} /></li>)}</ul>
      {reports.data && <Pagination page={page} count={reports.data.count} onChange={setPage} />}
    </div>
  )
}

/** Formations, offres d'emploi ou missions : consultation globale et suspension des contenus litigieux. */
export function ContentPage({ kind, title, subtitle }: { kind: 'trainings' | 'jobs' | 'missions' | 'marketplace'; title: string; subtitle: string }) {
  const queryClient = useQueryClient()
  const [q, setQ] = useState('')
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const [pending, setPending] = useState<{ id: string; title: string; action: 'suspend' | 'restore' } | null>(null)
  const list = useQuery({ queryKey: ['admin', kind, q, status, page], queryFn: () => adminApi.content(kind, { q, status, page }) })
  const run = useMutation({
    mutationFn: ({ id, action, reason }: { id: string; action: string; reason: string }) => adminApi.contentAction(kind, id, action, reason),
    onSuccess: async () => {
      setPending(null)
      await queryClient.invalidateQueries({ queryKey: ['admin'] })
    },
  })
  return (
    <div className="space-y-5">
      <PageHeader title={title} subtitle={subtitle} />
      <Card className="grid gap-3 sm:grid-cols-2">
        <Field label="Rechercher">{({ inputId }) => <TextInput id={inputId} type="search" value={q} onChange={(e) => { setQ(e.target.value); setPage(1) }} />}</Field>
        <Field label="Statut">
          {({ inputId }) => (
            <SelectInput id={inputId} value={status} onChange={(e) => { setStatus(e.target.value); setPage(1) }}>
              <option value="">Tous</option><option value="PENDING_REVIEW">En attente de validation</option><option value="PUBLISHED">Publiés</option><option value="SUSPENDED">Suspendus</option>
              <option value="DRAFT">Brouillons</option><option value="CANCELLED">Annulés</option><option value="COMPLETED">Terminés</option><option value="FILLED">Pourvus</option>
            </SelectInput>
          )}
        </Field>
      </Card>
      {list.isPending && <LoadingState />}
      {list.isError && <ErrorState error={list.error} onRetry={() => list.refetch()} />}
      {list.data?.count === 0 && <EmptyState icon={ClipboardCheck} title="Aucun contenu">Aucun résultat pour ces filtres.</EmptyState>}
      <ul className="space-y-3">
        {list.data?.results.map((item) => (
          <li key={item.id}>
            <Card className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="font-semibold text-primary-900">{item.title}</h2>
                <p className="text-sm text-muted">{item.owner} · {item.status_label} · créé le {when(item.created_at)}{item.reports ? ` · ${item.reports} signalement(s)` : ''}</p>
              </div>
              <div className="flex flex-wrap gap-2">
                <Link to={item.detail_path} className="inline-flex min-h-11 items-center px-3 text-sm font-medium text-primary-800 hover:underline">Voir la page publique</Link>
                {item.status === 'SUSPENDED' || item.suspended_by_admin ? (
                  <Button variant="secondary" onClick={() => setPending({ id: item.id, title: item.title, action: 'restore' })}>Rétablir</Button>
                ) : (
                  <Button variant="secondary" onClick={() => setPending({ id: item.id, title: item.title, action: 'suspend' })}>Suspendre</Button>
                )}
              </div>
            </Card>
          </li>
        ))}
      </ul>
      {list.data && <Pagination page={page} count={list.data.count} onChange={setPage} />}
      {pending && (
        <ReasonDialog
          title={`${pending.action === 'suspend' ? 'Suspendre' : 'Rétablir'} « ${pending.title} » ?`}
          confirmLabel={pending.action === 'suspend' ? 'Suspendre' : 'Rétablir'}
          requireReason={pending.action === 'suspend'}
          danger={pending.action === 'suspend'}
          busy={run.isPending}
          error={run.isError ? errorMessage(run.error) : null}
          onCancel={() => setPending(null)}
          onConfirm={(reason) => run.mutate({ id: pending.id, action: pending.action, reason })}
        />
      )}
    </div>
  )
}
