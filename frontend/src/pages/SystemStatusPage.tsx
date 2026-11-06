import { useQueryClient } from '@tanstack/react-query'
import { Database, Monitor, RefreshCw, Server } from 'lucide-react'
import type { ReactNode } from 'react'
import { ServiceStatusBadge } from '../components/common/ServiceStatus'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { Container } from '../components/ui/Container'
import { appEnv } from '../config/env'
import { useOnlineStatus } from '../hooks/useOnlineStatus'
import {
  STATUS_REFRESH_MS,
  systemStatusKeys,
  toServiceState,
  useBackendHealth,
  useDatabaseHealth,
  type ServiceState,
} from '../hooks/useSystemStatus'
import { ApiError } from '../services/api'

const EXTENSION_LABELS: Record<string, string> = {
  postgis: 'PostGIS (géographie)',
  pg_trgm: 'pg_trgm (recherche approchée)',
  unaccent: 'unaccent (recherche sans accents)',
}

function formatTime(timestamp: number): string {
  return timestamp ? new Date(timestamp).toLocaleTimeString('fr-FR') : '—'
}

function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : 'Erreur inconnue.'
}

function StatusCard({
  title,
  icon,
  state,
  children,
}: {
  title: string
  icon: ReactNode
  state: ServiceState
  children: ReactNode
}) {
  return (
    <Card role="region" aria-label={title} className="flex flex-col gap-4">
      <div className="flex items-center justify-between gap-3">
        <h2 className="flex items-center gap-2 font-semibold text-ink">
          {icon}
          {title}
        </h2>
        <ServiceStatusBadge state={state} />
      </div>
      <dl className="space-y-1.5 text-sm">{children}</dl>
    </Card>
  )
}

function Detail({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="flex justify-between gap-4">
      <dt className="text-muted">{label}</dt>
      <dd className="text-right font-medium text-ink">{value}</dd>
    </div>
  )
}

export function SystemStatusPage() {
  const queryClient = useQueryClient()
  const isOnline = useOnlineStatus()
  const backend = useBackendHealth()
  const database = useDatabaseHealth()

  const backendState = toServiceState(backend)
  const databaseState = toServiceState(database)
  const isRefreshing = backend.isFetching || database.isFetching

  const databaseError =
    database.error instanceof ApiError && database.error.isUnavailable
      ? "Backend injoignable : l'état de la base ne peut pas être vérifié."
      : database.error instanceof ApiError && database.error.status === 503
        ? "Le backend répond mais n'arrive pas à joindre la base de données."
        : errorMessage(database.error)

  return (
    <Container className="py-12">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-3xl font-bold text-primary-900">État du système</h1>
          <p className="mt-2 text-muted">
            Résultats réels des vérifications techniques, actualisés toutes les {STATUS_REFRESH_MS / 1000} secondes.
          </p>
        </div>
        <Button
          variant="secondary"
          onClick={() => queryClient.invalidateQueries({ queryKey: systemStatusKeys.all })}
          disabled={isRefreshing}
        >
          <RefreshCw aria-hidden="true" className={isRefreshing ? 'size-4 animate-spin' : 'size-4'} />
          Actualiser
        </Button>
      </div>

      <div className="mt-8 grid gap-4 md:grid-cols-3">
        <StatusCard
          title="Frontend"
          icon={<Monitor aria-hidden="true" className="size-5 text-primary-700" />}
          state="operational"
        >
          <Detail label="Application" value="Chargée dans le navigateur" />
          <Detail label="Mode" value={appEnv.mode} />
          <Detail label="Réseau du navigateur" value={isOnline ? 'En ligne' : 'Hors ligne'} />
          <Detail label="API configurée" value={<span className="break-all">{appEnv.apiBaseUrl}</span>} />
        </StatusCard>

        <StatusCard
          title="Backend (API)"
          icon={<Server aria-hidden="true" className="size-5 text-primary-700" />}
          state={backendState}
        >
          {backend.data && (
            <>
              <Detail label="Version de l'API" value={backend.data.api_version} />
              <Detail label="Environnement" value={backend.data.environment} />
              <Detail label="Heure du serveur" value={new Date(backend.data.timestamp).toLocaleTimeString('fr-FR')} />
            </>
          )}
          {backend.isError && <p className="text-danger">{errorMessage(backend.error)}</p>}
          <Detail label="Dernière vérification" value={formatTime(backend.dataUpdatedAt || backend.errorUpdatedAt)} />
        </StatusCard>

        <StatusCard
          title="Base de données"
          icon={<Database aria-hidden="true" className="size-5 text-primary-700" />}
          state={databaseState}
        >
          {database.data && (
            <>
              <Detail label="Moteur" value="PostgreSQL" />
              <Detail label="Temps de réponse" value={`${database.data.latency_ms} ms`} />
              {Object.entries(database.data.extensions).map(([name, installed]) => (
                <Detail
                  key={name}
                  label={EXTENSION_LABELS[name] ?? name}
                  value={installed ? 'Installée' : 'Absente'}
                />
              ))}
            </>
          )}
          {database.isError && <p className="text-danger">{databaseError}</p>}
          <Detail
            label="Dernière vérification"
            value={formatTime(database.dataUpdatedAt || database.errorUpdatedAt)}
          />
        </StatusCard>
      </div>
    </Container>
  )
}
