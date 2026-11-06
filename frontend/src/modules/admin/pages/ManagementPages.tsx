import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BadgeCheck, Building2 } from 'lucide-react'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { AttachmentLink } from '../../../components/common/AuthFile'
import { EmptyState, ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Pagination } from '../../../components/common/Pagination'
import { Badge } from '../../../components/ui/Badge'
import { Button } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Field, FormAlert, SelectInput, TextInput } from '../../../components/ui/Form'
import type { VerificationItem } from '../../../types/admin'
import { errorMessage } from '../../../utils/errors'
import { formatDate } from '../../../utils/format'
import { adminApi } from '../api'
import { DataTable, PageHeader, ReasonDialog } from '../AdminKit'
import { when } from '../when'

// --------------------------------------------------------------------------
// Rôles
// --------------------------------------------------------------------------
export function RolesPage() {
  const queryClient = useQueryClient()
  const [role, setRole] = useState('')
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState('')
  const [target, setTarget] = useState<{ id: string; name: string; mode: 'assign' | 'revoke'; role: string } | null>(null)
  const [selectedRole, setSelectedRole] = useState('PROFESSIONAL')
  const roles = useQuery({ queryKey: ['admin', 'roles'], queryFn: adminApi.roles })
  const members = useQuery({ queryKey: ['admin', 'role-users', role, page], queryFn: () => adminApi.roleUsers(role, { page }), enabled: Boolean(role) })
  const candidates = useQuery({ queryKey: ['admin', 'users', 'role-search', search], queryFn: () => adminApi.users({ q: search }), enabled: search.trim().length >= 3 })
  const change = useMutation({
    mutationFn: ({ mode, userId, roleCode, note, password }: { mode: 'assign' | 'revoke'; userId: string; roleCode: string; note: string; password: string }) =>
      mode === 'assign' ? adminApi.assignRole(userId, roleCode, note, password) : adminApi.revokeRole(userId, roleCode, note, password),
    onSuccess: async () => {
      setTarget(null)
      await queryClient.invalidateQueries({ queryKey: ['admin'] })
    },
  })
  const privileged = (code: string) => roles.data?.find((r) => r.code === code)?.privileged ?? false

  return (
    <div className="space-y-5">
      <PageHeader title="Rôles" subtitle="Un seul système de rôles pour toute la plateforme. Les rôles administratifs sont réservés aux super-administrateurs et exigent une confirmation par mot de passe." />
      {roles.isPending && <LoadingState />}
      {roles.isError && <ErrorState error={roles.error} onRetry={() => roles.refetch()} />}
      <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {roles.data?.map((item) => (
          <li key={item.code}>
            <Card className="space-y-1">
              <div className="flex items-center justify-between gap-2">
                <h2 className="font-semibold text-primary-900">{item.name}</h2>
                {item.privileged && <Badge tone="danger">Protégé</Badge>}
              </div>
              <p className="text-sm text-muted">{item.description}</p>
              <p className="text-sm"><strong>{item.members}</strong> membre(s) actif(s)</p>
              <Button variant="secondary" onClick={() => { setRole(item.code); setPage(1) }}>Voir les membres</Button>
            </Card>
          </li>
        ))}
      </ul>

      {role && (
        <Card className="space-y-3">
          <h2 className="font-semibold text-primary-900">Membres : {roles.data?.find((r) => r.code === role)?.name}</h2>
          {members.isPending && <LoadingState />}
          {members.data?.count === 0 && <p className="text-sm text-muted">Aucun membre.</p>}
          {members.data && members.data.count > 0 && (
            <DataTable
              caption="Membres du rôle"
              rows={members.data.results}
              rowKey={(u) => u.id}
              columns={[
                { header: 'Nom', cell: (u) => <Link to={`/admin-dashboard/users/${u.id}`} className="text-primary-800 hover:underline">{`${u.first_name} ${u.last_name}`.trim() || u.phone_number}</Link> },
                { header: 'Statut', cell: (u) => (u.is_active ? 'Actif' : 'Suspendu') },
                { header: 'Action', cell: (u) => <Button variant="ghost" onClick={() => setTarget({ id: u.id, name: u.first_name, mode: 'revoke', role })}>Retirer ce rôle</Button> },
              ]}
            />
          )}
          {members.data && <Pagination page={page} count={members.data.count} onChange={setPage} />}
        </Card>
      )}

      <Card className="space-y-3">
        <h2 className="font-semibold text-primary-900">Attribuer un rôle</h2>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Rechercher l’utilisateur (3 caractères minimum)">{({ inputId }) => <TextInput id={inputId} type="search" value={search} onChange={(e) => setSearch(e.target.value)} />}</Field>
          <Field label="Rôle à attribuer">
            {({ inputId }) => <SelectInput id={inputId} value={selectedRole} onChange={(e) => setSelectedRole(e.target.value)}>{roles.data?.map((r) => <option key={r.code} value={r.code}>{r.name}</option>)}</SelectInput>}
          </Field>
        </div>
        <ul className="divide-y divide-line">
          {candidates.data?.results.map((u) => (
            <li key={u.id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm">
              <span>{`${u.first_name} ${u.last_name}`.trim()} · {u.phone_number}</span>
              <Button variant="secondary" onClick={() => setTarget({ id: u.id, name: u.first_name, mode: 'assign', role: selectedRole })}>Attribuer</Button>
            </li>
          ))}
        </ul>
        <p className="text-xs text-muted">Les demandes de rôle des utilisateurs se traitent dans <Link className="underline" to="/mon-espace/administration/demandes-de-role">l’examen des demandes de rôle</Link>.</p>
      </Card>

      {target && (
        <ReasonDialog
          title={`${target.mode === 'assign' ? 'Attribuer' : 'Retirer'} le rôle « ${roles.data?.find((r) => r.code === target.role)?.name} » à ${target.name} ?`}
          confirmLabel={target.mode === 'assign' ? 'Attribuer' : 'Retirer'}
          requireReason
          requirePassword={privileged(target.role)}
          danger={target.mode === 'revoke'}
          busy={change.isPending}
          error={change.isError ? errorMessage(change.error) : null}
          onCancel={() => setTarget(null)}
          onConfirm={(note, password) => change.mutate({ mode: target.mode, userId: target.id, roleCode: target.role, note, password })}
        />
      )}
    </div>
  )
}

// --------------------------------------------------------------------------
// Vérifications
// --------------------------------------------------------------------------
const TONE: Record<string, 'neutral' | 'primary' | 'accent' | 'success' | 'danger' | 'warning'> = {
  PENDING: 'warning', IN_REVIEW: 'primary', INFO_REQUESTED: 'accent', VALIDATED: 'success', REJECTED: 'danger', SUSPENDED: 'danger',
}
const VERIFICATION_ACTIONS: Record<string, { label: string; reason?: boolean; danger?: boolean }> = {
  start_review: { label: 'Prendre en charge' },
  request_info: { label: 'Demander des informations', reason: true },
  validate: { label: 'Valider' },
  reject: { label: 'Refuser', reason: true, danger: true },
  suspend: { label: 'Suspendre', reason: true, danger: true },
}

function VerificationCard({ item }: { item: VerificationItem }) {
  const queryClient = useQueryClient()
  const [action, setAction] = useState<string | null>(null)
  const run = useMutation({
    mutationFn: ({ name, note }: { name: string; note: string }) => adminApi.verificationAction(item.id, name, note),
    onSuccess: async () => {
      setAction(null)
      await queryClient.invalidateQueries({ queryKey: ['admin'] })
    },
  })
  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="font-semibold text-primary-900">{item.kind_label} — {item.applicant.name}</h2>
          <p className="text-sm text-muted">{item.subject} · demandée le {formatDate(item.created_at)}</p>
        </div>
        <Badge tone={TONE[item.status]}>{item.status_label}</Badge>
      </div>
      {item.message && <p className="whitespace-pre-line text-sm"><strong>Message du demandeur :</strong> {item.message}</p>}
      {item.requested_info && <p className="text-sm"><strong>Informations demandées :</strong> {item.requested_info}</p>}
      {item.decision_note && <p className="text-sm"><strong>Décision :</strong> {item.decision_note}</p>}
      <div>
        <h3 className="text-sm font-semibold">Documents privés ({item.documents.length})</h3>
        <ul className="mt-1 flex flex-wrap gap-2">
          {item.documents.map((doc) => (
            <li key={doc.id}><AttachmentLink path={`/admin/verifications/${item.id}/documents/${doc.id}/`} name={doc.original_name} size={doc.size_bytes} /></li>
          ))}
          {item.documents.length === 0 && <li className="text-sm text-muted">Aucun document joint.</li>}
        </ul>
      </div>
      <details className="text-sm">
        <summary className="cursor-pointer font-medium">Historique ({item.events.length})</summary>
        <ul className="mt-1 space-y-1">{item.events.map((e) => <li key={e.id}>{when(e.created_at)} — <strong>{e.action_label}</strong> ({e.actor}){e.note ? ` : ${e.note}` : ''}</li>)}</ul>
      </details>
      {run.isError && <FormAlert tone="error">{errorMessage(run.error)}</FormAlert>}
      <div className="flex flex-wrap gap-2">
        {item.allowed_actions.map((name) => (
          <Button key={name} variant={name === 'validate' ? 'primary' : 'secondary'} disabled={run.isPending} onClick={() => (VERIFICATION_ACTIONS[name].reason ? setAction(name) : run.mutate({ name, note: '' }))}>
            {VERIFICATION_ACTIONS[name].label}
          </Button>
        ))}
      </div>
      {action && (
        <ReasonDialog
          title={VERIFICATION_ACTIONS[action].label}
          confirmLabel={VERIFICATION_ACTIONS[action].label}
          danger={VERIFICATION_ACTIONS[action].danger}
          busy={run.isPending}
          error={run.isError ? errorMessage(run.error) : null}
          onCancel={() => setAction(null)}
          onConfirm={(note) => run.mutate({ name: action, note })}
        />
      )}
    </Card>
  )
}

export function VerificationsPage() {
  const [params] = useSearchParams()
  const [status, setStatus] = useState(params.get('status') ?? 'PENDING')
  const [kind, setKind] = useState('')
  const [q, setQ] = useState('')
  const [page, setPage] = useState(1)
  const list = useQuery({ queryKey: ['admin', 'verifications', status, kind, q, page, params.get('id')], queryFn: () => adminApi.verifications({ status, kind, q, page, id: params.get('id') ?? '' }) })
  return (
    <div className="space-y-5">
      <PageHeader title="Vérifications" subtitle="Dossiers d’identité, d’activité, de qualifications et d’organisations. Les documents restent privés : ils ne sont jamais exposés publiquement." />
      <Card className="grid gap-3 sm:grid-cols-3">
        <Field label="Statut">
          {({ inputId }) => (
            <SelectInput id={inputId} value={status} onChange={(e) => { setStatus(e.target.value); setPage(1) }}>
              <option value="">Tous</option><option value="PENDING">En attente</option><option value="IN_REVIEW">En cours d’examen</option><option value="INFO_REQUESTED">Informations demandées</option>
              <option value="VALIDATED">Validés</option><option value="REJECTED">Refusés</option><option value="SUSPENDED">Suspendus</option>
            </SelectInput>
          )}
        </Field>
        <Field label="Type">
          {({ inputId }) => (
            <SelectInput id={inputId} value={kind} onChange={(e) => { setKind(e.target.value); setPage(1) }}>
              <option value="">Tous</option><option value="IDENTITY">Identité</option><option value="ACTIVITY">Activité professionnelle</option><option value="QUALIFICATION">Qualification ou diplôme</option><option value="ORGANIZATION">Organisation</option>
            </SelectInput>
          )}
        </Field>
        <Field label="Rechercher">{({ inputId }) => <TextInput id={inputId} type="search" value={q} onChange={(e) => { setQ(e.target.value); setPage(1) }} />}</Field>
      </Card>
      {list.isPending && <LoadingState />}
      {list.isError && <ErrorState error={list.error} onRetry={() => list.refetch()} />}
      {list.data?.count === 0 && <EmptyState icon={BadgeCheck} title="Aucun dossier">Les demandes de vérification apparaîtront ici.</EmptyState>}
      <ul className="space-y-4">{list.data?.results.map((item) => <li key={item.id}><VerificationCard item={item} /></li>)}</ul>
      {list.data && <Pagination page={page} count={list.data.count} onChange={setPage} />}
    </div>
  )
}

// --------------------------------------------------------------------------
// Organisations
// --------------------------------------------------------------------------
export function OrganizationsPage() {
  const queryClient = useQueryClient()
  const [q, setQ] = useState('')
  const [type, setType] = useState('')
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const [target, setTarget] = useState<{ id: string; name: string; status: string } | null>(null)
  const list = useQuery({ queryKey: ['admin', 'organizations', q, type, status, page], queryFn: () => adminApi.organizations({ q, type, status, page }) })
  const change = useMutation({
    mutationFn: ({ id, value, note }: { id: string; value: string; note: string }) => adminApi.setOrganizationStatus(id, value, note),
    onSuccess: async () => {
      setTarget(null)
      await queryClient.invalidateQueries({ queryKey: ['admin'] })
    },
  })
  return (
    <div className="space-y-5">
      <PageHeader title="Organisations" subtitle="Centres de formation, entreprises et organisations. Une organisation n’est présentée comme « vérifiée » qu’après examen d’un justificatif." />
      <Card className="grid gap-3 sm:grid-cols-3">
        <Field label="Rechercher">{({ inputId }) => <TextInput id={inputId} type="search" value={q} onChange={(e) => { setQ(e.target.value); setPage(1) }} />}</Field>
        <Field label="Type">
          {({ inputId }) => (
            <SelectInput id={inputId} value={type} onChange={(e) => { setType(e.target.value); setPage(1) }}>
              <option value="">Tous</option><option value="TRAINING_CENTER">Centre de formation</option><option value="COMPANY">Entreprise</option><option value="WORKSHOP">Atelier</option><option value="ASSOCIATION">Association</option><option value="COOPERATIVE">Coopérative</option><option value="OTHER">Autre</option>
            </SelectInput>
          )}
        </Field>
        <Field label="Vérification">
          {({ inputId }) => (
            <SelectInput id={inputId} value={status} onChange={(e) => { setStatus(e.target.value); setPage(1) }}>
              <option value="">Toutes</option><option value="UNVERIFIED">Non vérifiée</option><option value="PENDING">En cours</option><option value="VERIFIED">Vérifiée</option><option value="REJECTED">Non confirmée</option>
            </SelectInput>
          )}
        </Field>
      </Card>
      {list.isPending && <LoadingState />}
      {list.isError && <ErrorState error={list.error} onRetry={() => list.refetch()} />}
      {list.data?.count === 0 && <EmptyState icon={Building2} title="Aucune organisation">Aucune organisation ne correspond.</EmptyState>}
      {list.data && list.data.count > 0 && (
        <DataTable
          caption="Organisations"
          rows={list.data.results}
          rowKey={(o) => o.id}
          columns={[
            { header: 'Organisation', cell: (o) => <span><strong>{o.organization_name}</strong><br /><span className="text-xs text-muted">{o.type_label} · responsable : {o.owner.name}</span></span> },
            { header: 'N° déclaré', cell: (o) => o.registration_number || '—' },
            { header: 'Vérification', cell: (o) => <Badge tone={o.verification_status === 'VERIFIED' ? 'success' : o.verification_status === 'REJECTED' ? 'danger' : 'neutral'}>{o.verification_label}</Badge> },
            { header: 'Dossiers', cell: (o) => o.verifications.length ? <Link to="/admin-dashboard/verifications?status=" className="text-primary-800 hover:underline">{o.verifications.length} dossier(s)</Link> : '—' },
            { header: 'Action', cell: (o) => <Button variant="ghost" onClick={() => setTarget({ id: o.id, name: o.organization_name, status: o.verification_status })}>Changer le statut</Button> },
          ]}
        />
      )}
      {list.data && <Pagination page={page} count={list.data.count} onChange={setPage} />}
      {target && <StatusDialog target={target} busy={change.isPending} error={change.isError ? errorMessage(change.error) : null} onCancel={() => setTarget(null)} onConfirm={(value, note) => change.mutate({ id: target.id, value, note })} />}
    </div>
  )
}

function StatusDialog({ target, busy, error, onCancel, onConfirm }: { target: { name: string; status: string }; busy: boolean; error: string | null; onCancel: () => void; onConfirm: (status: string, note: string) => void }) {
  const [value, setValue] = useState(target.status)
  return (
    <ReasonDialog
      title={`Statut de vérification de ${target.name}`}
      confirmLabel="Enregistrer"
      busy={busy}
      error={error}
      description={
        <Field label="Nouveau statut">
          {({ inputId }) => (
            <SelectInput id={inputId} value={value} onChange={(e) => setValue(e.target.value)}>
              <option value="UNVERIFIED">Non vérifiée</option><option value="PENDING">Vérification en cours</option><option value="VERIFIED">Vérifiée (justificatif examiné)</option><option value="REJECTED">Non confirmée</option>
            </SelectInput>
          )}
        </Field>
      }
      onCancel={onCancel}
      onConfirm={(note) => onConfirm(value, note)}
    />
  )
}

