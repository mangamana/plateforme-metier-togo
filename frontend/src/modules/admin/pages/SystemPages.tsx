import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Download } from 'lucide-react'
import { useState } from 'react'
import { saveBlobFile } from '../../../components/common/downloads'
import { EmptyState, ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Pagination } from '../../../components/common/Pagination'
import { Badge } from '../../../components/ui/Badge'
import { Button } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Checkbox, Field, FormAlert, SelectInput, TextArea, TextInput } from '../../../components/ui/Form'
import type { CategoryRow, PlatformSettings } from '../../../types/admin'
import { errorMessage } from '../../../utils/errors'
import { adminApi } from '../api'
import { DataTable, PageHeader, ReasonDialog } from '../AdminKit'
import { when } from '../when'

const MODELS = [
  { value: 'categories', label: 'Catégories professionnelles' },
  { value: 'professions', label: 'Métiers' },
  { value: 'specialties', label: 'Spécialités' },
  { value: 'skills', label: 'Compétences' },
  { value: 'locations', label: 'Régions, préfectures, communes' },
]

export function CategoriesPage() {
  const queryClient = useQueryClient()
  const [model, setModel] = useState('categories')
  const [q, setQ] = useState('')
  const [page, setPage] = useState(1)
  const [name, setName] = useState('')
  const [editing, setEditing] = useState<CategoryRow | null>(null)
  const list = useQuery({ queryKey: ['admin', 'categories', model, q, page], queryFn: () => adminApi.categories(model, { q, page }) })
  const refresh = () => queryClient.invalidateQueries({ queryKey: ['admin', 'categories'] })
  const create = useMutation({ mutationFn: () => adminApi.createCategory(model, { name }), onSuccess: async () => { setName(''); await refresh() } })
  const toggle = useMutation({ mutationFn: (row: CategoryRow) => adminApi.updateCategory(model, row.id, { is_active: !row.is_active }), onSuccess: refresh })
  const rename = useMutation({ mutationFn: ({ row, value }: { row: CategoryRow; value: string }) => adminApi.updateCategory(model, row.id, { name: value }), onSuccess: async () => { setEditing(null); await refresh() } })
  const error = create.error ?? toggle.error ?? rename.error
  const [value, setValue] = useState('')

  return (
    <div className="space-y-5">
      <PageHeader
        title="Référentiels"
        subtitle="Une entrée utilisée n’est jamais supprimée : elle est archivée (retirée des choix proposés) et reste lisible dans les données existantes. Les types de formation, de contrat et de mission sont des listes fixes du système, non modifiables ici."
      />
      <Card className="grid gap-3 sm:grid-cols-3 sm:items-end">
        <Field label="Référentiel">
          {({ inputId }) => <SelectInput id={inputId} value={model} onChange={(e) => { setModel(e.target.value); setPage(1) }}>{MODELS.map((m) => <option key={m.value} value={m.value}>{m.label}</option>)}</SelectInput>}
        </Field>
        <Field label="Rechercher">{({ inputId }) => <TextInput id={inputId} type="search" value={q} onChange={(e) => { setQ(e.target.value); setPage(1) }} />}</Field>
        {model !== 'locations' && model !== 'specialties' && model !== 'professions' && (
          <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); if (name.trim()) create.mutate() }}>
            <TextInput aria-label="Nouveau nom" value={name} placeholder="Nouvelle entrée" onChange={(e) => setName(e.target.value)} />
            <Button type="submit" disabled={create.isPending || !name.trim()}>Ajouter</Button>
          </form>
        )}
      </Card>
      {error && <FormAlert tone="error">{errorMessage(error)}</FormAlert>}
      {list.isPending && <LoadingState />}
      {list.isError && <ErrorState error={list.error} onRetry={() => list.refetch()} />}
      {list.data?.count === 0 && <EmptyState icon={Download} title="Aucune entrée">Aucune entrée ne correspond.</EmptyState>}
      {list.data && list.data.count > 0 && (
        <DataTable
          caption="Référentiel"
          rows={list.data.results}
          rowKey={(row) => String(row.id)}
          columns={[
            { header: 'Nom', cell: (row) => <span>{row.name}{row.parent ? <span className="block text-xs text-muted">{row.parent}</span> : null}</span> },
            { header: 'Détail', cell: (row) => row.extra || '—' },
            { header: 'Utilisé par', cell: (row) => `${row.usage} élément(s)` },
            { header: 'Statut', cell: (row) => (row.is_active ? <Badge tone="success">Actif</Badge> : <Badge>Archivé</Badge>) },
            {
              header: 'Actions',
              cell: (row) => (
                <span className="flex gap-1">
                  <Button variant="ghost" onClick={() => { setEditing(row); setValue(row.name) }}>Renommer</Button>
                  <Button variant="ghost" disabled={toggle.isPending} onClick={() => toggle.mutate(row)}>{row.is_active ? 'Archiver' : 'Restaurer'}</Button>
                </span>
              ),
            },
          ]}
        />
      )}
      {list.data && <Pagination page={page} count={list.data.count} onChange={setPage} />}
      {editing && (
        <ReasonDialog
          title={`Renommer « ${editing.name} »`}
          confirmLabel="Renommer"
          requireReason={false}
          busy={rename.isPending}
          error={rename.isError ? errorMessage(rename.error) : null}
          description={<Field label="Nouveau nom">{({ inputId }) => <TextInput id={inputId} value={value} onChange={(e) => setValue(e.target.value)} />}</Field>}
          onCancel={() => setEditing(null)}
          onConfirm={() => value.trim() && rename.mutate({ row: editing, value: value.trim() })}
        />
      )}
    </div>
  )
}

export function AuditPage() {
  const [q, setQ] = useState('')
  const [action, setAction] = useState('')
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const [page, setPage] = useState(1)
  const [exportError, setExportError] = useState('')
  const logs = useQuery({ queryKey: ['admin', 'audit', q, action, start, end, page], queryFn: () => adminApi.auditLogs({ q, action, start, end, page }) })
  const download = async () => {
    setExportError('')
    try {
      saveBlobFile(await adminApi.exportCsv('audit', { q, action, start, end }), 'artimets-journal-audit.csv')
    } catch {
      setExportError('Export réservé aux super-administrateurs.')
    }
  }
  return (
    <div className="space-y-5">
      <PageHeader
        title="Journal d’audit"
        subtitle="Trace des actions d’administration. Ajout seul : personne ne peut modifier ni effacer une entrée depuis l’interface."
        actions={<Button variant="secondary" onClick={download}><Download aria-hidden="true" className="size-4" />Exporter (CSV)</Button>}
      />
      <Card className="grid gap-3 sm:grid-cols-4">
        <Field label="Rechercher (cible, administrateur)">{({ inputId }) => <TextInput id={inputId} type="search" value={q} onChange={(e) => { setQ(e.target.value); setPage(1) }} />}</Field>
        <Field label="Action (ex. user.suspended)">{({ inputId }) => <TextInput id={inputId} value={action} onChange={(e) => { setAction(e.target.value); setPage(1) }} />}</Field>
        <Field label="Du">{({ inputId }) => <TextInput id={inputId} type="date" value={start} onChange={(e) => setStart(e.target.value)} />}</Field>
        <Field label="Au">{({ inputId }) => <TextInput id={inputId} type="date" value={end} onChange={(e) => setEnd(e.target.value)} />}</Field>
      </Card>
      {exportError && <FormAlert tone="error">{exportError}</FormAlert>}
      {logs.isPending && <LoadingState />}
      {logs.isError && <ErrorState error={logs.error} onRetry={() => logs.refetch()} />}
      {logs.data?.count === 0 && <EmptyState icon={Download} title="Aucune entrée">Aucune action ne correspond aux filtres.</EmptyState>}
      {logs.data && logs.data.count > 0 && (
        <DataTable
          caption="Journal d’audit"
          rows={logs.data.results}
          rowKey={(entry) => String(entry.id)}
          columns={[
            { header: 'Date', cell: (e) => when(e.created_at) },
            { header: 'Administrateur', cell: (e) => e.actor ?? 'Système' },
            { header: 'Action', cell: (e) => <code className="text-xs">{e.action}</code> },
            { header: 'Cible', cell: (e) => e.target_label || e.target_id },
            { header: 'Motif / détails', cell: (e) => (typeof e.details.reason === 'string' && e.details.reason ? e.details.reason : typeof e.details.note === 'string' ? e.details.note : '—') },
            { header: 'IP', cell: (e) => e.ip_address ?? '—' },
          ]}
        />
      )}
      {logs.data && <Pagination page={page} count={logs.data.count} onChange={setPage} />}
    </div>
  )
}

export function SettingsPage() {
  const queryClient = useQueryClient()
  const settings = useQuery({ queryKey: ['admin', 'settings'], queryFn: adminApi.settings })
  const [draft, setDraft] = useState<Partial<PlatformSettings>>({})
  const [confirm, setConfirm] = useState(false)
  const save = useMutation({
    mutationFn: (password: string) => adminApi.saveSettings({ ...draft, password }),
    onSuccess: async () => {
      setConfirm(false)
      setDraft({})
      await queryClient.invalidateQueries({ queryKey: ['admin', 'settings'] })
      await queryClient.invalidateQueries({ queryKey: ['public-settings'] })
    },
  })
  if (settings.isPending) return <LoadingState />
  if (settings.isError) return <ErrorState error={settings.error} onRetry={() => settings.refetch()} />
  const value = { ...settings.data, ...draft }
  const set = (patch: Partial<PlatformSettings>) => setDraft({ ...draft, ...patch })
  const dirty = Object.keys(draft).length > 0
  const tri = (v: boolean | null) => (v === null ? 'env' : v ? 'yes' : 'no')
  const parse = (v: string) => (v === 'env' ? null : v === 'yes')

  return (
    <div className="space-y-5">
      <PageHeader title="Paramètres" subtitle="Réglages non sensibles de la plateforme. Les clés secrètes et variables d’environnement ne sont jamais affichées ni modifiables ici." />
      <Card className="space-y-4">
        <h2 className="font-semibold text-primary-900">Informations publiques</h2>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Nom de la plateforme">{({ inputId }) => <TextInput id={inputId} value={value.platform_name} maxLength={80} onChange={(e) => set({ platform_name: e.target.value })} />}</Field>
          <Field label="E-mail de contact" optional>{({ inputId }) => <TextInput id={inputId} type="email" value={value.contact_email} onChange={(e) => set({ contact_email: e.target.value })} />}</Field>
          <Field label="Téléphone de contact" optional>{({ inputId }) => <TextInput id={inputId} value={value.contact_phone} onChange={(e) => set({ contact_phone: e.target.value })} />}</Field>
        </div>
        <Field label="Message d’information (bandeau public)" optional>{({ inputId }) => <TextArea id={inputId} rows={2} maxLength={300} value={value.public_message} onChange={(e) => set({ public_message: e.target.value })} />}</Field>
      </Card>
      <Card className="space-y-4">
        <h2 className="font-semibold text-primary-900">Publication et modération</h2>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Validation des formations avant publication">
            {({ inputId }) => (
              <SelectInput id={inputId} value={tri(value.require_training_approval)} onChange={(e) => set({ require_training_approval: parse(e.target.value) })}>
                <option value="env">Valeur de l’environnement</option><option value="yes">Toujours validée par un administrateur</option><option value="no">Publication immédiate</option>
              </SelectInput>
            )}
          </Field>
          <Field label="Validation des offres et missions avant publication">
            {({ inputId }) => (
              <SelectInput id={inputId} value={tri(value.require_job_approval)} onChange={(e) => set({ require_job_approval: parse(e.target.value) })}>
                <option value="env">Valeur de l’environnement</option><option value="yes">Toujours validée par un administrateur</option><option value="no">Publication immédiate</option>
              </SelectInput>
            )}
          </Field>
        </div>
      </Card>
      <Card className="space-y-3">
        <h2 className="font-semibold text-primary-900">Maintenance</h2>
        <Checkbox label="Activer le mode maintenance (les écritures des non-administrateurs sont suspendues)" checked={value.maintenance_mode} onChange={(e) => set({ maintenance_mode: e.target.checked })} />
        <Field label="Message de maintenance" optional>{({ inputId }) => <TextArea id={inputId} rows={2} maxLength={300} value={value.maintenance_message} onChange={(e) => set({ maintenance_message: e.target.value })} />}</Field>
      </Card>
      {save.isError && !confirm && <FormAlert tone="error">{errorMessage(save.error)}</FormAlert>}
      {save.isSuccess && !dirty && <FormAlert tone="success">Paramètres enregistrés.</FormAlert>}
      <div className="flex items-center gap-3">
        <Button disabled={!dirty} onClick={() => setConfirm(true)}>Enregistrer les modifications</Button>
        {settings.data.updated_at && <span className="text-xs text-muted">Dernière modification : {when(settings.data.updated_at)}</span>}
      </div>
      {confirm && (
        <ReasonDialog
          title="Enregistrer les paramètres ?"
          confirmLabel="Enregistrer"
          requireReason={false}
          requirePassword
          busy={save.isPending}
          error={save.isError ? errorMessage(save.error) : null}
          description={<p>Réservé aux super-administrateurs. Confirmez avec votre mot de passe.</p>}
          onCancel={() => setConfirm(false)}
          onConfirm={(_reason, password) => save.mutate(password)}
        />
      )}
    </div>
  )
}
