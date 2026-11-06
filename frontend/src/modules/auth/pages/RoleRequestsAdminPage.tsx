import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Badge } from '../../../components/ui/Badge'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { FormAlert } from '../../../components/ui/Form'
import { paths } from '../../../routes/paths'
import { ApiError } from '../../../services/api'
import type { RoleRequest } from '../../../types/auth'
import { authApi } from '../api'
import { formatPhone } from '../phone'

const QUERY_KEY = ['auth', 'role-requests', 'pending-admin']

function RequestItem({ request }: { request: RoleRequest }) {
  const queryClient = useQueryClient()
  const [note, setNote] = useState('')
  const [error, setError] = useState<string | null>(null)
  const noteId = `note-${request.id}`

  const decide = useMutation({
    mutationFn: (decision: 'approve' | 'reject') =>
      decision === 'approve'
        ? authApi.approveRoleRequest(request.id, note)
        : authApi.rejectRoleRequest(request.id, note),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: QUERY_KEY }),
    onError: (exc) => setError(exc instanceof ApiError ? exc.message : 'Décision impossible.'),
  })

  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="font-semibold text-ink">
            {request.user.first_name} {request.user.last_name} — {request.requested_role.name}
          </h2>
          <p className="text-sm text-muted">
            {formatPhone(request.user.phone_number)} · demandée le{' '}
            {new Date(request.created_at).toLocaleDateString('fr-FR')}
          </p>
        </div>
        <Badge tone={request.user.phone_verified ? 'success' : 'warning'}>
          {request.user.phone_verified ? 'Téléphone vérifié' : 'Téléphone non vérifié'}
        </Badge>
      </div>
      <p className="rounded-xl bg-sand-50 p-3 text-sm">
        {request.reason ? request.reason : <span className="text-muted">Aucune motivation fournie.</span>}
      </p>
      {error && <FormAlert tone="error">{error}</FormAlert>}
      <div className="space-y-1.5">
        <label htmlFor={noteId} className="text-sm font-medium">
          Motif de la décision <span className="font-normal text-muted">(obligatoire en cas de refus)</span>
        </label>
        <textarea
          id={noteId}
          value={note}
          onChange={(event) => setNote(event.target.value)}
          rows={2}
          maxLength={1000}
          className="w-full rounded-xl border border-line p-3"
        />
      </div>
      <div className="flex flex-wrap gap-2">
        <Button disabled={decide.isPending} onClick={() => decide.mutate('approve')}>
          Approuver
        </Button>
        <Button
          variant="secondary"
          disabled={decide.isPending || !note.trim()}
          onClick={() => decide.mutate('reject')}
        >
          Refuser
        </Button>
      </div>
    </Card>
  )
}

/** Examen des demandes de rôle soumises à validation (administrateurs ; contrôlé par l'API). */
export function RoleRequestsAdminPage() {
  const requests = useQuery({ queryKey: QUERY_KEY, queryFn: () => authApi.allRoleRequests('PENDING') })

  return (
    <Container className="max-w-3xl space-y-6 py-10">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-sm font-medium text-accent-700">Administration</p>
          <h1 className="text-3xl font-bold text-primary-900">Demandes de rôle en attente</h1>
        </div>
        <ButtonLink to={paths.dashboard} variant="ghost">
          Retour à mon espace
        </ButtonLink>
      </div>

      {requests.isPending && <p role="status" className="text-muted">Chargement des demandes…</p>}
      {requests.isError && (
        <FormAlert tone="error">
          {requests.error instanceof ApiError ? requests.error.message : 'Impossible de charger les demandes.'}
        </FormAlert>
      )}
      {requests.data && requests.data.results.length === 0 && (
        <Card className="text-center text-muted">Aucune demande en attente.</Card>
      )}
      <ul className="space-y-4">
        {requests.data?.results.map((request) => (
          <li key={request.id}>
            <RequestItem request={request} />
          </li>
        ))}
      </ul>
    </Container>
  )
}
