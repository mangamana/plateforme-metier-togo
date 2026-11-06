import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Receipt } from 'lucide-react'
import { useState } from 'react'
import { EmptyState, ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Pagination } from '../../../components/common/Pagination'
import { Badge } from '../../../components/ui/Badge'
import { Button } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Field, FormAlert, SelectInput, TextArea, TextInput } from '../../../components/ui/Form'
import type { AdminPlan } from '../../../types/admin'
import { errorMessage } from '../../../utils/errors'
import { formatXof } from '../../../utils/format'
import { adminApi } from '../api'
import { DataTable, PageHeader } from '../AdminKit'
import { when } from '../when'

type Draft = { code: string; name: string; description: string; features: string; price: string; duration_days: string; audience: string }
const EMPTY: Draft = { code: '', name: '', description: '', features: '', price: '0', duration_days: '30', audience: '' }

function PlanForm({ plan, onDone }: { plan: AdminPlan | null; onDone: () => void }) {
  const queryClient = useQueryClient()
  const [draft, setDraft] = useState<Draft>(
    plan
      ? { code: plan.code, name: plan.name, description: plan.description, features: plan.features, price: String(plan.price), duration_days: String(plan.duration_days), audience: plan.audience }
      : EMPTY,
  )
  const set = (key: keyof Draft, value: string) => setDraft((d) => ({ ...d, [key]: value }))
  const save = useMutation({
    mutationFn: () => {
      const { code, ...rest } = draft
      const payload = { ...rest, price: Number(rest.price), duration_days: Number(rest.duration_days) }
      return plan ? adminApi.updatePlan(plan.id, payload) : adminApi.createPlan({ code, ...payload })
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['admin', 'plans'] })
      onDone()
    },
  })
  return (
    <Card className="space-y-3">
      <h2 className="font-semibold text-primary-900">{plan ? `Modifier « ${plan.name} »` : 'Nouvelle formule'}</h2>
      <form className="grid gap-3 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); save.mutate() }}>
        {!plan && <Field label="Code (identifiant stable)">{({ inputId }) => <TextInput id={inputId} required value={draft.code} onChange={(e) => set('code', e.target.value)} />}</Field>}
        <Field label="Nom">{({ inputId }) => <TextInput id={inputId} required maxLength={80} value={draft.name} onChange={(e) => set('name', e.target.value)} />}</Field>
        <Field label="Prix (FCFA, 0 = gratuit)">{({ inputId }) => <TextInput id={inputId} inputMode="numeric" value={draft.price} onChange={(e) => set('price', e.target.value.replace(/\D/g, ''))} />}</Field>
        <Field label="Durée (jours)">{({ inputId }) => <TextInput id={inputId} inputMode="numeric" value={draft.duration_days} onChange={(e) => set('duration_days', e.target.value.replace(/\D/g, ''))} />}</Field>
        <Field label="Public visé" optional>{({ inputId }) => <TextInput id={inputId} maxLength={20} value={draft.audience} onChange={(e) => set('audience', e.target.value)} />}</Field>
        <Field label="Description" optional>{({ inputId }) => <TextInput id={inputId} maxLength={400} value={draft.description} onChange={(e) => set('description', e.target.value)} />}</Field>
        <div className="sm:col-span-2">
          <Field label="Avantages (un par ligne)" optional>{({ inputId }) => <TextArea id={inputId} rows={3} maxLength={1500} value={draft.features} onChange={(e) => set('features', e.target.value)} />}</Field>
        </div>
        {save.isError && <div className="sm:col-span-2"><FormAlert tone="error">{errorMessage(save.error)}</FormAlert></div>}
        <div className="flex gap-2 sm:col-span-2">
          <Button type="submit" disabled={save.isPending}>Enregistrer</Button>
          <Button type="button" variant="secondary" onClick={onDone}>Annuler</Button>
        </div>
      </form>
    </Card>
  )
}

export function PlansPage() {
  const queryClient = useQueryClient()
  const [page, setPage] = useState(1)
  const [editing, setEditing] = useState<AdminPlan | 'new' | null>(null)
  const list = useQuery({ queryKey: ['admin', 'plans', page], queryFn: () => adminApi.plans({ page }) })
  const toggle = useMutation({
    mutationFn: (plan: AdminPlan) => adminApi.updatePlan(plan.id, { is_active: !plan.is_active }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['admin', 'plans'] }),
  })
  return (
    <div className="space-y-5">
      <PageHeader
        title="Abonnements"
        subtitle="Formules proposées aux membres. Un changement de prix n’affecte pas les abonnements déjà payés. Les formules ne sont jamais supprimées : on les retire de l’offre."
        actions={<Button onClick={() => setEditing('new')}>Nouvelle formule</Button>}
      />
      {editing && <PlanForm key={editing === 'new' ? 'new' : editing.id} plan={editing === 'new' ? null : editing} onDone={() => setEditing(null)} />}
      {toggle.isError && <FormAlert tone="error">{errorMessage(toggle.error)}</FormAlert>}
      {list.isPending && <LoadingState />}
      {list.isError && <ErrorState error={list.error} onRetry={() => list.refetch()} />}
      {list.data && (
        <>
          <DataTable
            caption="Formules d’abonnement"
            rows={list.data.results}
            rowKey={(p) => String(p.id)}
            columns={[
              { header: 'Formule', cell: (p) => <span><strong>{p.name}</strong> <span className="text-xs text-muted">({p.code})</span></span> },
              { header: 'Prix', cell: (p) => (p.price === 0 ? 'Gratuit' : formatXof(p.price)) },
              { header: 'Durée', cell: (p) => `${p.duration_days} j` },
              { header: 'Abonnés actifs', cell: (p) => p.subscribers },
              { header: 'Statut', cell: (p) => (p.is_active ? <Badge tone="success">Proposée</Badge> : <Badge>Retirée</Badge>) },
              {
                header: 'Actions',
                cell: (p) => (
                  <span className="flex gap-2">
                    <Button variant="secondary" onClick={() => setEditing(p)}>Modifier</Button>
                    <Button variant="ghost" onClick={() => toggle.mutate(p)} disabled={toggle.isPending}>{p.is_active ? 'Retirer' : 'Proposer'}</Button>
                  </span>
                ),
              },
            ]}
          />
          <Pagination page={page} count={list.data.count} onChange={setPage} />
        </>
      )}
    </div>
  )
}

export function TransactionsAdminPage() {
  const [status, setStatus] = useState('')
  const [q, setQ] = useState('')
  const [page, setPage] = useState(1)
  const list = useQuery({ queryKey: ['admin', 'transactions', status, q, page], queryFn: () => adminApi.transactions({ status, q, page }) })
  return (
    <div className="space-y-5">
      <PageHeader title="Transactions" subtitle="Lecture seule : l’administration ne crée ni ne règle aucune transaction. Les transactions de test sont marquées « TEST »." />
      <Card className="grid gap-3 sm:grid-cols-2">
        <Field label="Référence ou nom">{({ inputId }) => <TextInput id={inputId} type="search" value={q} onChange={(e) => { setQ(e.target.value); setPage(1) }} />}</Field>
        <Field label="Statut">
          {({ inputId }) => (
            <SelectInput id={inputId} value={status} onChange={(e) => { setStatus(e.target.value); setPage(1) }}>
              <option value="">Tous</option><option value="PENDING">En attente</option><option value="SUCCEEDED">Réussies</option><option value="FAILED">Échouées</option><option value="CANCELLED">Annulées</option>
            </SelectInput>
          )}
        </Field>
      </Card>
      {list.isPending && <LoadingState />}
      {list.isError && <ErrorState error={list.error} onRetry={() => list.refetch()} />}
      {list.data?.count === 0 && <EmptyState icon={Receipt} title="Aucune transaction">Aucune transaction pour ces filtres.</EmptyState>}
      {list.data && list.data.count > 0 && (
        <>
          <DataTable
            caption="Transactions"
            rows={list.data.results}
            rowKey={(t) => t.id}
            columns={[
              { header: 'Référence', cell: (t) => t.reference },
              { header: 'Membre', cell: (t) => t.user },
              { header: 'Formule', cell: (t) => t.plan },
              { header: 'Montant', cell: (t) => formatXof(t.amount) },
              { header: 'Statut', cell: (t) => <span className="flex gap-1"><Badge tone={t.status === 'SUCCEEDED' ? 'success' : t.status === 'PENDING' ? 'warning' : 'danger'}>{t.status_label}</Badge>{t.is_test && <Badge tone="warning">TEST</Badge>}</span> },
              { header: 'Créée le', cell: (t) => when(t.created_at) },
            ]}
          />
          <Pagination page={page} count={list.data.count} onChange={setPage} />
        </>
      )}
    </div>
  )
}

