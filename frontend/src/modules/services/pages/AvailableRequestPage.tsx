import { useMutation, useQueryClient } from '@tanstack/react-query'
import { CalendarDays, MapPin, MessageSquare, Wallet } from 'lucide-react'
import { useState } from 'react'
import { useParams } from 'react-router'
import { AttachmentLink } from '../../../components/common/AuthFile'
import { ConfirmDialog } from '../../../components/common/ConfirmDialog'
import { ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { errorMessage } from '../../../utils/errors'
import { ProposalStatusBadge, RequestStatusBadge, UrgencyBadge } from '../../../components/common/StatusBadge'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { FormAlert } from '../../../components/ui/Form'
import { paths } from '../../../routes/paths'
import type { ProRequest } from '../../../types/services'
import { formatDate, formatXof } from '../../../utils/format'
import { useStartConversation } from '../../messaging/useStartConversation'
import { requestsApi, useRequest } from '../api'
import { ProGate } from '../components/ClientGate'
import { ProposalForm } from '../components/ProposalForm'
import { links } from '../links'
import { budgetLabel } from '../labels'

export function AvailableRequestPage() {
  return (
    <ProGate>
      <Detail />
    </ProGate>
  )
}

function Detail() {
  const { id } = useParams()
  const request = useRequest<ProRequest>(id)
  if (request.isPending) return <LoadingState label="Chargement de la demande…" />
  if (request.isError) {
    return (
      <Container className="max-w-3xl py-8">
        <ErrorState error={request.error} onRetry={() => request.refetch()} />
        <ButtonLink to={paths.availableRequests} variant="ghost" className="mt-4">
          Retour aux demandes
        </ButtonLink>
      </Container>
    )
  }
  return <ProRequestDetail request={request.data} />
}

function ProRequestDetail({ request }: { request: ProRequest }) {
  const queryClient = useQueryClient()
  const startConversation = useStartConversation()
  const [confirmStart, setConfirmStart] = useState(false)
  const start = useMutation({
    mutationFn: () => requestsApi.action(request.id, 'start'),
    onSuccess: async () => {
      setConfirmStart(false)
      await queryClient.invalidateQueries({ queryKey: ['requests'] })
    },
  })

  const canPropose = request.allowed_actions.includes('send_proposal')
  const mine = request.my_proposal

  return (
    <Container className="max-w-3xl space-y-6 py-8">
      <div>
        <ButtonLink to={request.is_selected_provider ? paths.myJobs : paths.availableRequests} variant="ghost" className="-ml-3">
          ← {request.is_selected_provider ? 'Mes prestations' : 'Demandes disponibles'}
        </ButtonLink>
        <h1 className="text-2xl font-bold text-primary-900">{request.title}</h1>
        <div className="mt-2 flex flex-wrap gap-2">
          <RequestStatusBadge status={request.status} />
          <UrgencyBadge urgency={request.urgency} />
        </div>
      </div>

      {(start.error || startConversation.error) && <FormAlert tone="error">{errorMessage(start.error ?? startConversation.error)}</FormAlert>}

      <Card className="space-y-4">
        <p className="text-sm text-muted">Demande de {request.client_name}</p>
        <p className="whitespace-pre-line">{request.description}</p>
        <dl className="grid gap-3 text-sm sm:grid-cols-2">
          <div className="flex gap-2">
            <Wallet aria-hidden="true" className="mt-0.5 size-4 text-muted" />
            <div>
              <dt className="text-muted">Budget</dt>
              <dd className="font-medium">{budgetLabel(request)}</dd>
            </div>
          </div>
          <div className="flex gap-2">
            <MapPin aria-hidden="true" className="mt-0.5 size-4 text-muted" />
            <div>
              <dt className="text-muted">Lieu</dt>
              <dd className="font-medium">{request.location_label || 'Non précisé'}</dd>
            </div>
          </div>
          <div className="flex gap-2">
            <CalendarDays aria-hidden="true" className="mt-0.5 size-4 text-muted" />
            <div>
              <dt className="text-muted">Date souhaitée</dt>
              <dd className="font-medium">{request.desired_date ? formatDate(request.desired_date) : 'Non précisée'}</dd>
            </div>
          </div>
        </dl>
        {request.is_selected_provider && request.address_details && (
          <p className="rounded-xl bg-primary-50 px-3 py-2 text-sm">Adresse précise : {request.address_details}</p>
        )}
        {request.agreed_amount != null && <p className="font-semibold">Montant convenu : {formatXof(request.agreed_amount)}</p>}
        {request.attachments.length > 0 && (
          <div className="flex flex-wrap gap-2">
            {request.attachments.map((attachment) => (
              <AttachmentLink key={attachment.id} path={attachment.download_path} name={attachment.original_name} size={attachment.size_bytes} kind={attachment.kind} />
            ))}
          </div>
        )}
        <div className="flex flex-wrap gap-2 border-t border-line pt-4">
          <Button
            variant="secondary"
            disabled={startConversation.isPending}
            onClick={() => startConversation.mutate({ request: request.id })}
          >
            <MessageSquare aria-hidden="true" className="size-4" />
            Écrire au client
          </Button>
          {request.allowed_actions.includes('start') && <Button onClick={() => setConfirmStart(true)}>Démarrer la prestation</Button>}
        </div>
      </Card>

      {mine && (
        <Card className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="font-semibold">Votre proposition : {formatXof(mine.amount)}</p>
            <ProposalStatusBadge status={mine.status} />
          </div>
          <ButtonLink to={links.proposalDetail(mine.id)} variant="secondary">
            Voir ou gérer ma proposition
          </ButtonLink>
        </Card>
      )}

      {canPropose && (!mine || mine.status === 'WITHDRAWN') && <ProposalForm requestId={request.id} />}
      {canPropose && mine?.status === 'REJECTED' && (
        <FormAlert tone="info">Votre proposition a été refusée : vous ne pouvez plus répondre à cette demande.</FormAlert>
      )}
      {!canPropose && request.status !== 'PUBLISHED' && !request.is_selected_provider && (
        <FormAlert tone="info">Cette demande n’accepte plus de propositions.</FormAlert>
      )}

      <ConfirmDialog
        open={confirmStart}
        title="Démarrer la prestation ?"
        confirmLabel="Démarrer"
        busy={start.isPending}
        onCancel={() => setConfirmStart(false)}
        onConfirm={() => start.mutate()}
      >
        <p>Le client sera prévenu que la prestation a commencé.</p>
      </ConfirmDialog>
    </Container>
  )
}
