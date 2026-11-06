import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BadgeCheck, Images, MapPin, MessageSquare } from 'lucide-react'
import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { AttachmentLink } from '../../../components/common/AuthFile'
import { ConfirmDialog } from '../../../components/common/ConfirmDialog'
import { ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { errorMessage } from '../../../utils/errors'
import { ReputationLine } from '../../../components/common/Rating'
import { ProposalStatusBadge } from '../../../components/common/StatusBadge'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { Field, FormAlert, TextArea } from '../../../components/ui/Form'
import { paths } from '../../../routes/paths'
import { formatDate, formatXof } from '../../../utils/format'
import { useAuth } from '../../auth/useAuth'
import { useStartConversation } from '../../messaging/useStartConversation'
import { proposalsApi } from '../api'
import { ProposalForm } from '../components/ProposalForm'
import { REVIEW_CRITERIA, formatDateTime } from '../labels'
import { links } from '../links'

type Decision = 'accept' | 'reject' | 'withdraw'

/** Détail d'une proposition, vu par le client (qui décide) ou par son auteur (qui la gère). */
export function ProposalDetailPage() {
  const { id = '' } = useParams()
  const { user } = useAuth()
  const queryClient = useQueryClient()
  const proposal = useQuery({ queryKey: ['proposals', 'detail', id], queryFn: () => proposalsApi.get(id) })
  const startConversation = useStartConversation()
  const [confirm, setConfirm] = useState<Decision | null>(null)
  const [note, setNote] = useState('')
  const [editing, setEditing] = useState(false)

  const decide = useMutation({
    mutationFn: (action: Decision) => proposalsApi.decide(id, action, note),
    onSuccess: async () => {
      setConfirm(null)
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['proposals'] }),
        queryClient.invalidateQueries({ queryKey: ['requests'] }),
      ])
    },
  })

  if (proposal.isPending) return <LoadingState label="Chargement de la proposition…" />
  if (proposal.isError) {
    return (
      <Container className="max-w-3xl py-8">
        <ErrorState error={proposal.error} onRetry={() => proposal.refetch()} />
      </Container>
    )
  }

  const data = proposal.data
  const pro = data.professional
  const isClient = data.request.client_id === user?.id
  const can = (action: string) => data.allowed_actions.includes(action)
  const backTo = isClient ? links.requestDetail(data.request.id) : paths.myProposals

  return (
    <Container className="max-w-3xl space-y-6 py-8">
      <div>
        <ButtonLink to={backTo} variant="ghost" className="-ml-3">
          ← {isClient ? 'Retour à la demande' : 'Mes propositions'}
        </ButtonLink>
        <h1 className="text-2xl font-bold text-primary-900">Proposition pour « {data.request.title} »</h1>
        <div className="mt-2 flex items-center gap-2">
          <ProposalStatusBadge status={data.status} />
          <span className="text-sm text-muted">Envoyée le {formatDateTime(data.created_at)}</span>
        </div>
      </div>

      {(decide.error || startConversation.error) && (
        <FormAlert tone="error">{errorMessage(decide.error ?? startConversation.error)}</FormAlert>
      )}

      <Card className="space-y-4">
        <p className="text-3xl font-bold text-primary-800">{formatXof(data.amount)}</p>
        <dl className="grid gap-3 text-sm sm:grid-cols-3">
          <div>
            <dt className="text-muted">Délai de réalisation</dt>
            <dd className="font-medium">{data.delay_days} jour{data.delay_days > 1 ? 's' : ''}</dd>
          </div>
          <div>
            <dt className="text-muted">Disponible à partir du</dt>
            <dd className="font-medium">{data.available_from ? formatDate(data.available_from) : 'Non précisé'}</dd>
          </div>
          <div>
            <dt className="text-muted">Proposition valable jusqu’au</dt>
            <dd className="font-medium">{data.valid_until ? formatDate(data.valid_until) : 'Sans limite'}</dd>
          </div>
        </dl>
        <div>
          <h2 className="text-sm font-semibold text-primary-900">Description</h2>
          <p className="whitespace-pre-line">{data.description}</p>
        </div>
        {data.conditions && (
          <div>
            <h2 className="text-sm font-semibold text-primary-900">Conditions</h2>
            <p className="whitespace-pre-line">{data.conditions}</p>
          </div>
        )}
        {data.has_attachment && (
          <AttachmentLink path={`/proposals/${data.id}/attachment/`} name={data.attachment_name || 'Devis joint'} />
        )}
        {data.decision_note && <p className="text-sm text-muted">Message : {data.decision_note}</p>}

        <div className="flex flex-wrap gap-2 border-t border-line pt-4">
          {isClient && can('accept') && <Button onClick={() => setConfirm('accept')}>Accepter</Button>}
          {isClient && can('reject') && (
            <Button variant="secondary" onClick={() => setConfirm('reject')}>
              Refuser
            </Button>
          )}
          {!isClient && can('edit') && (
            <Button variant="secondary" onClick={() => setEditing((value) => !value)}>
              {editing ? 'Fermer la modification' : 'Modifier ma proposition'}
            </Button>
          )}
          {!isClient && can('withdraw') && (
            <Button variant="secondary" onClick={() => setConfirm('withdraw')}>
              Retirer ma proposition
            </Button>
          )}
          {data.status !== 'WITHDRAWN' && (
            <Button
              variant="ghost"
              disabled={startConversation.isPending}
              onClick={() =>
                startConversation.mutate(
                  isClient ? { request: data.request.id, proposal: data.id } : { request: data.request.id },
                )
              }
            >
              <MessageSquare aria-hidden="true" className="size-4" />
              {isClient ? 'Poser une question' : 'Écrire au client'}
            </Button>
          )}
        </div>
      </Card>

      {editing && <ProposalForm requestId={data.request.id} proposal={data} onDone={() => setEditing(false)} />}

      {isClient && (
        <Card className="space-y-3">
          <h2 className="text-lg font-semibold text-primary-900">Le professionnel</h2>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="space-y-1">
              <p className="flex items-center gap-1.5 font-semibold">
                {pro.name}
                {pro.phone_verified && <BadgeCheck aria-label="Téléphone vérifié" className="size-4 text-primary-600" />}
              </p>
              <p className="text-sm text-muted">{pro.title || pro.profession}</p>
              {pro.location && (
                <p className="flex items-center gap-1 text-sm text-muted">
                  <MapPin aria-hidden="true" className="size-4" />
                  {pro.location}
                </p>
              )}
              <ReputationLine reputation={pro.reputation} />
              <p className="flex items-center gap-1 text-sm text-muted">
                <Images aria-hidden="true" className="size-4" />
                {pro.portfolio_count} réalisation{pro.portfolio_count > 1 ? 's' : ''}
                {pro.years_of_experience != null && ` · ${pro.years_of_experience} ans d’expérience`}
              </p>
            </div>
            <ButtonLink to={links.publicProfile(pro.slug)} variant="secondary">
              Voir le profil, le portfolio et les avis
            </ButtonLink>
          </div>
          {pro.reputation.count > 0 && (
            <ul className="grid gap-1 text-sm sm:grid-cols-2">
              {REVIEW_CRITERIA.map((criterion) => {
                const key = criterion.key.replace('rating_', '') as keyof typeof pro.reputation.criteria
                const value = pro.reputation.criteria[key]
                return (
                  <li key={criterion.key} className="flex justify-between">
                    <span className="text-muted">{criterion.label}</span>
                    <strong>{value?.toString().replace('.', ',') ?? '—'}/5</strong>
                  </li>
                )
              })}
            </ul>
          )}
        </Card>
      )}
      {!isClient && (
        <p className="text-sm text-muted">
          <Link to={links.availableRequest(data.request.id)} className="font-medium text-primary-800 hover:underline">
            Voir la demande
          </Link>
        </p>
      )}

      <ConfirmDialog
        open={confirm === 'accept'}
        title="Accepter cette proposition ?"
        confirmLabel="Accepter la proposition"
        busy={decide.isPending}
        onCancel={() => setConfirm(null)}
        onConfirm={() => decide.mutate('accept')}
      >
        <p>
          {pro.name} sera retenu pour {formatXof(data.amount)}. Les autres propositions seront refusées automatiquement.
          La plateforme ne gère aucun paiement.
        </p>
      </ConfirmDialog>
      <ConfirmDialog
        open={confirm === 'reject'}
        title="Refuser cette proposition ?"
        confirmLabel="Refuser"
        danger
        busy={decide.isPending}
        onCancel={() => setConfirm(null)}
        onConfirm={() => decide.mutate('reject')}
      >
        <Field label="Message au professionnel" optional>
          {({ inputId }) => <TextArea id={inputId} rows={2} maxLength={255} value={note} onChange={(e) => setNote(e.target.value)} />}
        </Field>
      </ConfirmDialog>
      <ConfirmDialog
        open={confirm === 'withdraw'}
        title="Retirer votre proposition ?"
        confirmLabel="Retirer"
        danger
        busy={decide.isPending}
        onCancel={() => setConfirm(null)}
        onConfirm={() => decide.mutate('withdraw')}
      >
        <p>Le client sera prévenu. Vous pourrez renvoyer une nouvelle proposition tant que la demande est ouverte.</p>
      </ConfirmDialog>
    </Container>
  )
}
