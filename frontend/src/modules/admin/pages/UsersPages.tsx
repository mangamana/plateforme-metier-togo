import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Users } from 'lucide-react'
import { useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router'
import { EmptyState, ErrorState, LoadingState, } from '../../../components/common/EmptyState'
import { Pagination } from '../../../components/common/Pagination'
import { Badge } from '../../../components/ui/Badge'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Field, FormAlert, SelectInput, TextInput } from '../../../components/ui/Form'
import { errorMessage } from '../../../utils/errors'
import { formatDate } from '../../../utils/format'
import { adminApi } from '../api'
import { DataTable, PageHeader, ReasonDialog } from '../AdminKit'
import { when } from '../when'

export function UsersPage() {
  const [params, setParams] = useSearchParams()
  const [page, setPage] = useState(1)
  const q = params.get('q') ?? ''
  const role = params.get('role') ?? ''
  const status = params.get('status') ?? ''
  const roles = useQuery({ queryKey: ['admin', 'roles'], queryFn: adminApi.roles })
  const users = useQuery({ queryKey: ['admin', 'users', q, role, status, page], queryFn: () => adminApi.users({ q, role, status, page }) })
  const set = (name: string, value: string) => {
    const copy = new URLSearchParams(params)
    if (value) copy.set(name, value)
    else copy.delete(name)
    setParams(copy, { replace: true })
    setPage(1)
  }
  return (
    <div className="space-y-5">
      <PageHeader title="Utilisateurs" subtitle="Recherche, filtres, fiches et suspension de comptes. Toute action sensible est journalisée." />
      <Card className="grid gap-3 sm:grid-cols-3">
        <Field label="Rechercher (nom, téléphone, e-mail)">{({ inputId }) => <TextInput id={inputId} type="search" value={q} onChange={(e) => set('q', e.target.value)} />}</Field>
        <Field label="Rôle">
          {({ inputId }) => (
            <SelectInput id={inputId} value={role} onChange={(e) => set('role', e.target.value)}>
              <option value="">Tous</option>
              {roles.data?.map((item) => <option key={item.code} value={item.code}>{item.name}</option>)}
            </SelectInput>
          )}
        </Field>
        <Field label="Statut">
          {({ inputId }) => (
            <SelectInput id={inputId} value={status} onChange={(e) => set('status', e.target.value)}>
              <option value="">Tous</option><option value="active">Actifs</option><option value="suspended">Suspendus</option><option value="unverified">Téléphone non vérifié</option>
            </SelectInput>
          )}
        </Field>
      </Card>
      {users.isPending && <LoadingState />}
      {users.isError && <ErrorState error={users.error} onRetry={() => users.refetch()} />}
      {users.data?.count === 0 && <EmptyState icon={Users} title="Aucun utilisateur ne correspond">Modifiez les filtres de recherche.</EmptyState>}
      {users.data && users.data.count > 0 && (
        <>
          <p role="status" className="text-sm text-muted">{users.data.count} compte(s)</p>
          <DataTable
            caption="Utilisateurs"
            rows={users.data.results}
            rowKey={(user) => user.id}
            columns={[
              { header: 'Nom', cell: (u) => <Link to={`/admin-dashboard/users/${u.id}`} className="font-medium text-primary-800 hover:underline">{`${u.first_name} ${u.last_name}`.trim() || u.display_name || '—'}</Link> },
              { header: 'Téléphone', cell: (u) => u.phone_number },
              { header: 'Rôles', cell: (u) => <span className="flex flex-wrap gap-1">{u.roles.map((r) => <Badge key={r.code}>{r.name}</Badge>)}</span> },
              { header: 'Statut', cell: (u) => (u.is_active ? <Badge tone="success">Actif</Badge> : <Badge tone="danger">Suspendu</Badge>) },
              { header: 'Inscrit le', cell: (u) => formatDate(u.date_joined) },
            ]}
          />
          <Pagination page={page} count={users.data.count} onChange={setPage} />
        </>
      )}
    </div>
  )
}

export function UserDetailPage() {
  const { id = '' } = useParams()
  const queryClient = useQueryClient()
  const user = useQuery({ queryKey: ['admin', 'user', id], queryFn: () => adminApi.user(id) })
  const [dialog, setDialog] = useState<'suspend' | 'reactivate' | null>(null)
  const act = useMutation({
    mutationFn: ({ kind, reason }: { kind: 'suspend' | 'reactivate'; reason: string }) =>
      kind === 'suspend' ? adminApi.suspendUser(id, reason) : adminApi.reactivateUser(id, reason),
    onSuccess: async () => {
      setDialog(null)
      await queryClient.invalidateQueries({ queryKey: ['admin'] })
    },
  })
  if (user.isPending) return <LoadingState />
  if (user.isError) return <ErrorState error={user.error} onRetry={() => user.refetch()} />
  const u = user.data
  return (
    <div className="space-y-5">
      <PageHeader
        title={`${u.first_name} ${u.last_name}`.trim() || u.phone_number}
        subtitle={`Inscrit le ${formatDate(u.date_joined)}`}
        actions={
          <>
            <ButtonLink to="/admin-dashboard/users" variant="secondary">← Liste</ButtonLink>
            {u.is_active ? <Button variant="secondary" onClick={() => setDialog('suspend')}>Suspendre le compte</Button> : <Button onClick={() => setDialog('reactivate')}>Réactiver le compte</Button>}
          </>
        }
      />
      {act.isError && <FormAlert tone="error">{errorMessage(act.error)}</FormAlert>}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="space-y-2">
          <h2 className="font-semibold text-primary-900">Identité et coordonnées</h2>
          <dl className="grid grid-cols-2 gap-2 text-sm">
            <div><dt className="text-muted">Téléphone</dt><dd>{u.phone_number} {u.phone_verified ? '(vérifié)' : '(non vérifié)'}</dd></div>
            <div><dt className="text-muted">E-mail</dt><dd>{u.email ?? '—'}</dd></div>
            <div><dt className="text-muted">Statut</dt><dd>{u.is_active ? 'Actif' : 'Suspendu'}{u.is_superuser ? ' · super-administrateur' : ''}</dd></div>
            <div><dt className="text-muted">Rôles</dt><dd>{u.roles.map((r) => r.name).join(', ') || '—'}</dd></div>
          </dl>
        </Card>
        <Card className="space-y-2">
          <h2 className="font-semibold text-primary-900">Activité</h2>
          <dl className="grid grid-cols-2 gap-2 text-sm">
            {Object.entries(u.activity).map(([key, value]) => <div key={key}><dt className="text-muted">{key.replace(/_/g, ' ')}</dt><dd className="font-bold">{value}</dd></div>)}
          </dl>
        </Card>
        <Card className="space-y-2">
          <h2 className="font-semibold text-primary-900">Vérifications</h2>
          {u.verifications.length === 0 && <p className="text-sm text-muted">Aucune demande de vérification.</p>}
          <ul className="space-y-1 text-sm">{u.verifications.map((v) => <li key={v.id}>{v.kind_label} — <Link to={`/admin-dashboard/verifications?id=${v.id}`} className="text-primary-800 hover:underline">{v.status_label}</Link></li>)}</ul>
        </Card>
        <Card className="space-y-2">
          <h2 className="font-semibold text-primary-900">Historique administratif</h2>
          {u.history.length === 0 && <p className="text-sm text-muted">Aucune action administrative.</p>}
          <ul className="space-y-1 text-sm">{u.history.map((h) => <li key={h.id}><strong>{h.action}</strong> par {h.actor} <span className="text-muted">({when(h.created_at)})</span>{typeof h.details.reason === 'string' && h.details.reason ? ` — ${h.details.reason}` : ''}</li>)}</ul>
        </Card>
      </div>
      {dialog && (
        <ReasonDialog
          title={dialog === 'suspend' ? 'Suspendre ce compte ?' : 'Réactiver ce compte ?'}
          confirmLabel={dialog === 'suspend' ? 'Suspendre' : 'Réactiver'}
          danger={dialog === 'suspend'}
          busy={act.isPending}
          error={act.isError ? errorMessage(act.error) : null}
          description={dialog === 'suspend' ? <p>La personne sera déconnectée immédiatement et ne pourra plus se connecter. Ses contenus ne sont pas supprimés (règles de conservation).</p> : undefined}
          onCancel={() => setDialog(null)}
          onConfirm={(reason) => act.mutate({ kind: dialog, reason })}
        />
      )}
    </div>
  )
}
