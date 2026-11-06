import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Badge } from '../../../components/ui/Badge'
import { Button } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { FormAlert } from '../../../components/ui/Form'
import { ApiError } from '../../../services/api'
import type { Role, RoleRequestStatus } from '../../../types/auth'
import { authApi } from '../api'
import { useAuth } from '../useAuth'

const STATUS_LABELS: Record<RoleRequestStatus, { label: string; tone: 'warning' | 'success' | 'danger' }> = {
  PENDING: { label: 'En attente', tone: 'warning' },
  APPROVED: { label: 'Approuvée', tone: 'success' },
  REJECTED: { label: 'Refusée', tone: 'danger' },
}

function errorText(error: unknown) {
  return error instanceof ApiError ? error.message : 'Une erreur est survenue.'
}

/** Activation d'un rôle libre ou demande d'un rôle soumis à validation, et suivi des demandes. */
export function RoleRequestPanel() {
  const { user, reloadUser } = useAuth()
  const queryClient = useQueryClient()
  const [selected, setSelected] = useState<Role | null>(null)
  const [reason, setReason] = useState('')
  const [feedback, setFeedback] = useState<{ tone: 'success' | 'error'; text: string } | null>(null)

  const roles = useQuery({ queryKey: ['auth', 'roles'], queryFn: authApi.roles, staleTime: 5 * 60_000 })
  const requests = useQuery({ queryKey: ['auth', 'role-requests', 'mine'], queryFn: authApi.myRoleRequests })

  const createRequest = useMutation({
    mutationFn: ({ role, motivation }: { role: Role; motivation: string }) =>
      authApi.createRoleRequest(role.code, motivation),
    onSuccess: async (result) => {
      setFeedback({
        tone: 'success',
        text:
          result.status === 'APPROVED'
            ? `Le rôle « ${result.requested_role.name} » est activé.`
            : `Votre demande pour « ${result.requested_role.name} » a été transmise à l'administration.`,
      })
      setSelected(null)
      setReason('')
      await Promise.all([reloadUser(), queryClient.invalidateQueries({ queryKey: ['auth', 'role-requests'] })])
    },
    onError: (error) => setFeedback({ tone: 'error', text: errorText(error) }),
  })

  if (!user) return null

  const owned = new Set(user.roles.map((role) => role.code))
  const pending = new Set(
    (requests.data?.results ?? []).filter((r) => r.status === 'PENDING').map((r) => r.requested_role.code),
  )
  const available = (roles.data ?? []).filter(
    (role) => role.assignment_policy !== 'ADMIN_ONLY' && !owned.has(role.code),
  )
  const history = (requests.data?.results ?? []).filter((r) => !r.auto_approved)

  return (
    <Card className="space-y-5">
      <div>
        <h2 className="text-lg font-semibold text-ink">Activer un autre rôle</h2>
        <p className="mt-1 text-sm text-muted">
          Certains rôles s'activent immédiatement ; les centres de formation et recruteurs sont validés par
          l'administration. Les rôles d'agent, de modérateur et d'administrateur sont attribués uniquement par
          l'administration.
        </p>
      </div>

      {feedback && <FormAlert tone={feedback.tone}>{feedback.text}</FormAlert>}
      {roles.isError && <FormAlert tone="error">Impossible de charger la liste des rôles.</FormAlert>}
      {roles.isPending && <p className="text-sm text-muted">Chargement des rôles…</p>}

      {roles.data && available.length === 0 && (
        <p className="text-sm text-muted">Vous avez déjà activé tous les rôles accessibles.</p>
      )}

      <ul className="grid gap-3 sm:grid-cols-2">
        {available.map((role) => {
          const isPending = pending.has(role.code)
          const needsApproval = role.assignment_policy === 'REQUIRES_APPROVAL'
          return (
            <li key={role.code} className="flex flex-col gap-3 rounded-xl border border-line p-4">
              <div>
                <p className="font-medium text-ink">{role.name}</p>
                <p className="mt-0.5 text-sm text-muted">{role.description}</p>
              </div>
              {needsApproval && <Badge tone="accent" className="self-start">Soumis à validation</Badge>}
              {isPending ? (
                <Badge tone="warning" className="self-start">Demande en attente</Badge>
              ) : (
                <Button
                  variant={needsApproval ? 'secondary' : 'primary'}
                  className="self-start"
                  disabled={createRequest.isPending}
                  onClick={() => {
                    setFeedback(null)
                    if (needsApproval) setSelected(role)
                    else createRequest.mutate({ role, motivation: '' })
                  }}
                >
                  {needsApproval ? 'Demander ce rôle' : 'Activer'}
                </Button>
              )}
            </li>
          )
        })}
      </ul>

      {selected && (
        <form
          className="space-y-3 rounded-xl bg-sand-50 p-4"
          onSubmit={(event) => {
            event.preventDefault()
            createRequest.mutate({ role: selected, motivation: reason })
          }}
        >
          <label htmlFor="role-request-reason" className="block text-sm font-medium">
            Motivation pour le rôle « {selected.name} » (facultatif)
          </label>
          <textarea
            id="role-request-reason"
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            maxLength={1000}
            rows={3}
            className="w-full rounded-xl border border-line bg-white p-3"
            placeholder="Nom de votre structure, activité, localisation…"
          />
          <div className="flex flex-wrap gap-2">
            <Button type="submit" disabled={createRequest.isPending}>
              {createRequest.isPending ? 'Envoi…' : 'Envoyer la demande'}
            </Button>
            <Button variant="ghost" onClick={() => setSelected(null)}>
              Annuler
            </Button>
          </div>
        </form>
      )}

      {history.length > 0 && (
        <div>
          <h3 className="mb-2 font-semibold text-ink">Mes demandes</h3>
          <ul className="divide-y divide-line rounded-xl border border-line">
            {history.map((request) => {
              const status = STATUS_LABELS[request.status]
              return (
                <li key={request.id} className="flex flex-col gap-1 p-3 sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <p className="font-medium">{request.requested_role.name}</p>
                    <p className="text-xs text-muted">
                      Demandée le {new Date(request.created_at).toLocaleDateString('fr-FR')}
                      {request.review_note && ` — ${request.review_note}`}
                    </p>
                  </div>
                  <Badge tone={status.tone} className="self-start sm:self-auto">
                    {status.label}
                  </Badge>
                </li>
              )
            })}
          </ul>
        </div>
      )}
    </Card>
  )
}
