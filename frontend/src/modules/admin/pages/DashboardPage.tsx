import { useQuery } from '@tanstack/react-query'
import { Download } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'
import { ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { saveBlobFile } from '../../../components/common/downloads'
import { Button } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Field, SelectInput, TextInput } from '../../../components/ui/Form'
import { adminApi } from '../api'
import { BarChart, HorizontalBars, PageHeader } from '../AdminKit'

const CARDS: { key: keyof import('../../../types/admin').DashboardData['totals']; label: string; to?: string }[] = [
  { key: 'users', label: 'Utilisateurs actifs', to: '/admin-dashboard/users' },
  { key: 'new_users', label: 'Nouveaux utilisateurs (période)' },
  { key: 'professionals', label: 'Professionnels' },
  { key: 'clients', label: 'Clients' },
  { key: 'trainers', label: 'Formateurs' },
  { key: 'training_centers', label: 'Centres de formation', to: '/admin-dashboard/organizations' },
  { key: 'companies', label: 'Entreprises et organisations', to: '/admin-dashboard/organizations' },
  { key: 'trainings_published', label: 'Formations publiées', to: '/admin-dashboard/trainings' },
  { key: 'jobs_published', label: 'Offres d’emploi', to: '/admin-dashboard/jobs' },
  { key: 'missions_published', label: 'Missions temporaires', to: '/admin-dashboard/missions' },
  { key: 'service_requests', label: 'Demandes de services' },
  { key: 'applications', label: 'Candidatures' },
  { key: 'reviews_published', label: 'Avis publiés' },
  { key: 'open_reports', label: 'Signalements en attente', to: '/admin-dashboard/reports' },
  { key: 'pending_verifications', label: 'Vérifications à traiter', to: '/admin-dashboard/verifications' },
  { key: 'pending_moderation', label: 'Contenus à valider', to: '/admin-dashboard/moderation' },
]

export function AdminDashboardPage() {
  const [granularity, setGranularity] = useState('month')
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const data = useQuery({ queryKey: ['admin', 'dashboard', granularity, start, end], queryFn: () => adminApi.dashboard({ period: granularity, start, end }) })
  const [exporting, setExporting] = useState('')
  const [exportError, setExportError] = useState('')

  const download = async (name: string) => {
    setExporting(name)
    setExportError('')
    try {
      saveBlobFile(await adminApi.exportCsv(name, { period: granularity, start, end }), `artimets-${name}.csv`)
    } catch {
      setExportError('Export impossible (droits insuffisants ou erreur serveur).')
    } finally {
      setExporting('')
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader title="Tableau de bord" subtitle="Indicateurs calculés en temps réel à partir des données de la plateforme." />
      <Card className="grid gap-3 sm:grid-cols-4 sm:items-end">
        <Field label="Granularité">
          {({ inputId }) => (
            <SelectInput id={inputId} value={granularity} onChange={(e) => setGranularity(e.target.value)}>
              <option value="day">Jour</option><option value="week">Semaine</option><option value="month">Mois</option><option value="year">Année</option>
            </SelectInput>
          )}
        </Field>
        <Field label="Du" optional>{({ inputId }) => <TextInput id={inputId} type="date" value={start} onChange={(e) => setStart(e.target.value)} />}</Field>
        <Field label="Au" optional>{({ inputId }) => <TextInput id={inputId} type="date" value={end} onChange={(e) => setEnd(e.target.value)} />}</Field>
        {data.data && <p className="text-xs text-muted">Période affichée : {data.data.period.start} → {data.data.period.end}</p>}
      </Card>

      {data.isPending && <LoadingState label="Calcul des statistiques…" />}
      {data.isError && <ErrorState error={data.error} onRetry={() => data.refetch()} />}
      {data.data && (
        <>
          <ul className="grid grid-cols-2 gap-3 md:grid-cols-4">
            {CARDS.map((card) => (
              <li key={card.key} className="rounded-2xl border border-line bg-white p-4">
                <p className="text-2xl font-bold text-primary-900">{data.data.totals[card.key]}</p>
                <p className="text-sm text-muted">{card.to ? <Link to={card.to} className="hover:underline">{card.label}</Link> : card.label}</p>
              </li>
            ))}
          </ul>
          <div className="grid gap-4 lg:grid-cols-2">
            <Card><BarChart title="Évolution des inscriptions" points={data.data.charts.registrations} /></Card>
            <Card><BarChart title="Formations créées" points={data.data.charts.trainings} /></Card>
            <Card><BarChart title="Offres et missions créées" points={data.data.charts.opportunities} /></Card>
            <Card><BarChart title="Demandes de services" points={data.data.charts.service_requests} /></Card>
            <Card><BarChart title="Candidatures à des offres" points={data.data.charts.applications} /></Card>
            <Card>
              <h2 className="mb-2 text-sm font-semibold text-primary-900">Activité sur la période</h2>
              <dl className="grid grid-cols-2 gap-2 text-sm">
                <div><dt className="text-muted">Demandes</dt><dd className="font-bold">{data.data.activity.new_requests}</dd></div>
                <div><dt className="text-muted">Formations</dt><dd className="font-bold">{data.data.activity.new_trainings}</dd></div>
                <div><dt className="text-muted">Offres et missions</dt><dd className="font-bold">{data.data.activity.new_opportunities}</dd></div>
                <div><dt className="text-muted">Candidatures</dt><dd className="font-bold">{data.data.activity.new_applications}</dd></div>
                <div><dt className="text-muted">Avis</dt><dd className="font-bold">{data.data.activity.new_reviews}</dd></div>
              </dl>
            </Card>
            <Card><HorizontalBars title="Répartition des profils par rôle" rows={data.data.charts.profiles_by_role.map((r) => ({ label: r.label, count: r.count }))} /></Card>
            <Card><HorizontalBars title="Professionnels publiés par région" rows={data.data.charts.professionals_by_region.map((r) => ({ label: r.region, count: r.count }))} /></Card>
          </div>
          <Card className="space-y-2">
            <h2 className="text-sm font-semibold text-primary-900">Exports CSV (données minimales, sans coordonnées)</h2>
            <p className="text-xs text-muted">Chaque export est journalisé. Les exports de comptes sont réservés aux super-administrateurs.</p>
            <div className="flex flex-wrap gap-2">
              {[['registrations', 'Inscriptions'], ['opportunities', 'Offres et missions'], ['trainings', 'Formations'], ['users', 'Comptes (anonymisé)']].map(([name, label]) => (
                <Button key={name} variant="secondary" disabled={exporting === name} onClick={() => download(name)}>
                  <Download aria-hidden="true" className="size-4" />{label}
                </Button>
              ))}
            </div>
            {exportError && <p role="alert" className="text-sm text-danger">{exportError}</p>}
          </Card>
        </>
      )}
    </div>
  )
}
