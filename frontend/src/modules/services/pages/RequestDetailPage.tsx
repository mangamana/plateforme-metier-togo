import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarDays, Clock, MapPin, MessageSquare, Pencil, Star, Trash2, Wallet } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { AttachmentLink } from '../../../components/common/AuthFile'
import { ConfirmDialog } from '../../../components/common/ConfirmDialog'
import { EmptyState, ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { errorMessage } from '../../../utils/errors'
import { ReputationLine } from '../../../components/common/Rating'
import { RequestStatusBadge, UrgencyBadge } from '../../../components/common/StatusBadge'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { Field, FormAlert, TextArea } from '../../../components/ui/Form'
import { paths } from '../../../routes/paths'
import type { ClientRequest, Proposal } from '../../../types/services'
import { formatDate, formatXof } from '../../../utils/format'
import { useStartConversation } from '../../messaging/useStartConversation'
import { proposalsApi, requestsApi, useProposals, useRequest } from '../api'
import { ClientGate } from '../components/ClientGate'
import { ProposalCard } from '../components/ProposalCard'
import { ProposalsComparison } from '../components/ProposalsComparison'
import { ReviewForm } from '../components/ReviewForm'
import { budgetLabel, formatDateTime } from '../labels'
import { links } from '../links'

type Confirm = { kind: 'cancel' } | { kind: 'delete' } | { kind: 'complete' } | { kind: 'accept'; proposal: Proposal } | { kind: 'reject'; proposal: Proposal }

export function RequestDetailPage() {
  return (
    <ClientGate>
      <Detail />
    </ClientGate>
  )
}

function Detail() {
  const { id } = useParams()
  const request = useRequest<ClientRequest>(id)

  if (request.isPending) return <LoadingState label="Chargement de la demande…" />
  if (request.isError) {
    return (
      <Container className="max-w-3xl py-8">
        <ErrorState error={request.error} onRetry={() => request.refetch()} />
        <ButtonLink to={paths.myRequests} variant="ghost" className="mt-4">
          Retour à mes demandes
        </ButtonLink>
      </Container>
    )
  }
  return <RequestDetail request={request.data} />
}

function RequestDetail({ request }: { request: ClientRequest }) {
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const startConversation = useStartConversation()
  const [confirm, setConfirm] = useState<Confirm | null>(null)
  const [reason, setReason] = useState('')
  const [note, setNote] = useState('')
  const [notice, setNotice] = useState<string | null>(null)

  const proposals = useProposals({ scope: 'received', request: request.id, page_size: 100 })
  const events = useQuery({ queryKey: ['requests', 'events', request.id], queryFn: () => requestsApi.events(request.id) })

  const refresh = () => Promise.all([queryClient.invalidateQueries({ queryKey: ['requests'] }), queryClient.invalidateQueries({ queryKey: ['proposals'] })])

  const act = useMutation({
    mutationFn: async (action: Confirm) => {
      switch (action.kind) {
        case 'cancel':
          return requestsApi.action(request.id, 'cancel', { reason })
        case 'complete':
          return requestsApi.action(request.id, 'complete')
        case 'delete':
          return requestsApi.remove(request.id)
        case 'accept':
          return proposalsApi.decide(action.proposal.id, 'accept')
        case 'reject':
          return proposalsApi.decide(action.proposal.id, 'reject', note)
      }
    },
    onSuccess: async (_data, action) => {
      setConfirm(null)
      setReason('')
      setNote('')
      if (action.kind === 'delete') {
        await queryClient.invalidateQueries({ queryKey: ['requests'] })
        navigate(paths.myRequests)
        return
      }
      await refresh()
      setNotice(
        {
          cancel: 'La demande a été annulée.',
          complete: 'La prestation est marquée comme terminée. Vous pouvez maintenant laisser un avis.',
          accept: 'Proposition acceptée : les autres propositions ont été clôturées et les professionnels prévenus.',
          reject: 'Proposition refusée.',
          delete: '',
        }[action.kind],
      )
    },
  })
  const publish = useMutation({
    mutationFn: () => requestsApi.action(request.id, 'publish'),
    onSuccess: async () => {
      await refresh()
      setNotice('Votre demande est publiée : les professionnels concernés sont prévenus.')
    },
  })

  const can = (action: string) => request.allowed_actions.includes(action)
  const pending = (proposals.data?.results ?? []).filter((p) => p.status === 'PENDING')
  const accepted = proposals.data?.results.find((p) => p.status === 'ACCEPTED')
  const closed = (proposals.data?.results ?? []).filter((p) => p.status !== 'PENDING' && p.status !== 'ACCEPTED')
  const error = act.error ?? publish.error ?? startConversation.error

  return (
    <Container className="max-w-4xl space-y-6 py-8">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <ButtonLink to={paths.myRequests} variant="ghost" className="-ml-3">
            ← Mes demandes
          </ButtonLink>
          <h1 className="text-2xl font-bold text-primary-900">{request.title}</h1>
          <div className="mt-2 flex flex-wrap gap-2">
            <RequestStatusBadge status={request.status} />
            <UrgencyBadge urgency={request.urgency} />
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          {can('publish') && (
            <Button onClick={() => publish.mutate()} disabled={publish.isPending}>
              {publish.isPending ? 'Publication…' : 'Publier'}
            </Button>
          )}
          {can('edit') && (
            <ButtonLink to={links.editRequest(request.id)} variant="secondary">
              <Pencil aria-hidden="true" className="size-4" />
              Modifier
            </ButtonLink>
          )}
          {can('complete') && <Button onClick={() => setConfirm({ kind: 'complete' })}>Marquer comme terminée</Button>}
          {can('cancel') && (
            <Button variant="secondary" onClick={() => setConfirm({ kind: 'cancel' })}>
              Annuler la demande
            </Button>
          )}
          {can('delete') && (
            <Button variant="ghost" onClick={() => setConfirm({ kind: 'delete' })} aria-label="Supprimer le brouillon">
              <Trash2 aria-hidden="true" className="size-4" />
            </Button>
          )}
        </div>
      </div>

      {notice && <FormAlert tone="success">{notice}</FormAlert>}
      {error && <FormAlert tone="error">{errorMessage(error)}</FormAlert>}

      <Card className="space-y-4">
        <p className="whitespace-pre-line">{request.description}</p>
        <dl className="grid gap-3 text-sm sm:grid-cols-2">
          <Info icon={<Wallet className="size-4" />} label="Budget" value={budgetLabel(request)} />
          <Info icon={<MapPin className="size-4" />} label="Lieu" value={request.location_label || 'Non précisé'} />
          <Info icon={<CalendarDays className="size-4" />} label="Date souhaitée" value={request.desired_date ? formatDate(request.desired_date) : 'Non précisée'} />
          <Info
            icon={<Clock className="size-4" />}
            label="Publiée jusqu’au"
            value={request.expires_at ? formatDate(request.expires_at) : 'Pas encore publiée'}
          />
        </dl>
        {request.address_details && (
          <p className="text-sm text-muted">Adresse précise (privée) : {request.address_details}</p>
        )}
        {request.status === 'CANCELLED' && request.cancel_reason && (
          <p className="text-sm text-muted">Motif d’annulation : {request.cancel_reason}</p>
        )}
        {request.attachments.length > 0 && (
          <div className="flex flex-wrap gap-2">
            {request.attachments.map((attachment) => (
              <AttachmentLink
                key={attachment.id}
                path={attachment.download_path}
                name={attachment.original_name}
                size={attachment.size_bytes}
                kind={attachment.kind}
              />
            ))}
          </div>
        )}
      </Card>

      {request.provider && (
        <Card className="space-y-3">
          <h2 className="text-lg font-semibold text-primary-900">Prestataire retenu</h2>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <Link to={links.publicProfile(request.provider.slug)} className="font-semibold text-primary-800 hover:underline">
                {request.provider.name}
              </Link>
              <p className="text-sm text-muted">{request.provider.title}</p>
              <ReputationLine reputation={request.provider.reputation} />
              {request.agreed_amount != null && <p className="mt-1 font-semibold">Montant convenu : {formatXof(request.agreed_amount)}</p>}
            </div>
            <Button
              variant="secondary"
              disabled={startConversation.isPending}
              onClick={() => accepted && startConversation.mutate({ request: request.id, proposal: accepted.id })}
            >
              <MessageSquare aria-hidden="true" className="size-4" />
              Écrire au prestataire
            </Button>
          </div>
        </Card>
      )}

      {request.status === 'COMPLETED' && request.provider && (
        <Card className="space-y-3">
          <h2 className="flex items-center gap-2 text-lg font-semibold text-primary-900">
            <Star aria-hidden="true" className="size-5 text-accent-500" />
            Votre avis
          </h2>
          {request.review_id && <p className="text-sm text-muted">Vous avez déjà évalué cette prestation. Merci !</p>}
          {request.can_review && <ReviewForm requestId={request.id} providerName={request.provider.name} />}
          {!request.review_id && !request.can_review && (
            <p className="text-sm text-muted">Le délai pour évaluer cette prestation est dépassé.</p>
          )}
        </Card>
      )}

      {(request.status === 'PUBLISHED' || (proposals.data?.count ?? 0) > 0) && (
        <section aria-labelledby="proposals-title" className="space-y-4">
          <h2 id="proposals-title" className="text-lg font-semibold text-primary-900">
            Propositions reçues ({proposals.data?.count ?? request.proposals_count})
          </h2>
          {proposals.isPending && <LoadingState label="Chargement des propositions…" />}
          {proposals.isError && <ErrorState error={proposals.error} onRetry={() => proposals.refetch()} />}
          {proposals.data && proposals.data.count === 0 && (
            <EmptyState icon={MessageSquare} title="Aucune proposition pour le moment">
              Les professionnels concernés ont été prévenus. Vous serez notifié dès qu’une proposition arrive.
            </EmptyState>
          )}
          {pending.length > 1 && <ProposalsComparison proposals={pending} />}
          <ul className="space-y-3">
            {[...(accepted ? [accepted] : []), ...pending, ...closed].map((proposal) => (
              <li key={proposal.id}>
                <ProposalCard
                  proposal={proposal}
                  highlight={proposal.status === 'ACCEPTED'}
                  actions={
                    <>
                      {proposal.allowed_actions.includes('accept') && (
                        <Button onClick={() => setConfirm({ kind: 'accept', proposal })}>Accepter</Button>
                      )}
                      {proposal.allowed_actions.includes('reject') && (
                        <Button variant="secondary" onClick={() => setConfirm({ kind: 'reject', proposal })}>
                          Refuser
                        </Button>
                      )}
                      <Button
                        variant="ghost"
                        disabled={startConversation.isPending}
                        onClick={() => startConversation.mutate({ request: request.id, proposal: proposal.id })}
                      >
                        <MessageSquare aria-hidden="true" className="size-4" />
                        Poser une question
                      </Button>
                      <ButtonLink to={links.proposalDetail(proposal.id)} variant="ghost">
                        Voir le détail
                      </ButtonLink>
                    </>
                  }
                />
              </li>
            ))}
          </ul>
        </section>
      )}

      <Card className="space-y-3">
        <h2 className="text-lg font-semibold text-primary-900">Historique</h2>
        {events.isPending && <p className="text-sm text-muted">Chargement…</p>}
        <ol className="space-y-2 text-sm">
          {events.data?.map((event) => (
            <li key={event.id} className="flex flex-wrap justify-between gap-2">
              <span>
                <strong>{event.event_label}</strong>
                {event.note ? ` — ${event.note}` : ''} <span className="text-muted">({event.actor_name})</span>
              </span>
              <time dateTime={event.created_at} className="text-muted">
                {formatDateTime(event.created_at)}
              </time>
            </li>
          ))}
        </ol>
      </Card>

      <ConfirmDialog
        open={confirm?.kind === 'cancel'}
        title="Annuler cette demande ?"
        confirmLabel="Annuler la demande"
        danger
        busy={act.isPending}
        onCancel={() => setConfirm(null)}
        onConfirm={() => confirm && act.mutate(confirm)}
      >
        <p>Les professionnels ayant répondu seront prévenus. Cette action est définitive.</p>
        <Field label="Motif" optional>
          {({ inputId }) => <TextArea id={inputId} rows={2} maxLength={255} value={reason} onChange={(e) => setReason(e.target.value)} />}
        </Field>
      </ConfirmDialog>
      <ConfirmDialog
        open={confirm?.kind === 'delete'}
        title="Supprimer ce brouillon ?"
        confirmLabel="Supprimer"
        danger
        busy={act.isPending}
        onCancel={() => setConfirm(null)}
        onConfirm={() => confirm && act.mutate(confirm)}
      >
        <p>Le brouillon sera supprimé définitivement.</p>
      </ConfirmDialog>
      <ConfirmDialog
        open={confirm?.kind === 'complete'}
        title="Marquer la prestation comme terminée ?"
        confirmLabel="Oui, elle est terminée"
        busy={act.isPending}
        onCancel={() => setConfirm(null)}
        onConfirm={() => confirm && act.mutate(confirm)}
      >
        <p>Vous pourrez ensuite évaluer le professionnel. Aucun paiement n’est géré par la plateforme.</p>
      </ConfirmDialog>
      <ConfirmDialog
        open={confirm?.kind === 'accept'}
        title="Accepter cette proposition ?"
        confirmLabel="Accepter la proposition"
        busy={act.isPending}
        onCancel={() => setConfirm(null)}
        onConfirm={() => confirm && act.mutate(confirm)}
      >
        <p>
          {confirm?.kind === 'accept' &&
            `${confirm.proposal.professional.name} sera retenu pour ${formatXof(confirm.proposal.amount)}. `}
          Les autres propositions seront refusées automatiquement et leurs auteurs prévenus. Le règlement se fait
          directement entre vous : la plateforme ne gère aucun paiement.
        </p>
      </ConfirmDialog>
      <ConfirmDialog
        open={confirm?.kind === 'reject'}
        title="Refuser cette proposition ?"
        confirmLabel="Refuser"
        danger
        busy={act.isPending}
        onCancel={() => setConfirm(null)}
        onConfirm={() => confirm && act.mutate(confirm)}
      >
        <Field label="Message au professionnel" optional>
          {({ inputId }) => <TextArea id={inputId} rows={2} maxLength={255} value={note} onChange={(e) => setNote(e.target.value)} />}
        </Field>
      </ConfirmDialog>
    </Container>
  )
}

function Info({ icon, label, value }: { icon: React.ReactNode; label: string; value: string }) {
  return (
    <div className="flex items-start gap-2">
      <span aria-hidden="true" className="mt-0.5 text-muted">
        {icon}
      </span>
      <div>
        <dt className="text-muted">{label}</dt>
        <dd className="font-medium">{value}</dd>
      </div>
    </div>
  )
}
