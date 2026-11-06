import { useMutation } from '@tanstack/react-query'
import { ExternalLink, Play } from 'lucide-react'
import { ServiceStatusBadge } from '../components/common/ServiceStatus'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { Container } from '../components/ui/Container'
import { appEnv } from '../config/env'
import type { ServiceState } from '../hooks/useSystemStatus'
import { apiClient, toApiError } from '../services/api'
import { HEALTH_ENDPOINTS } from '../services/health'

type ProbeResult = {
  label: string
  path: string
  state: ServiceState
  httpStatus: number | null
  durationMs: number
  body: unknown
  message?: string
}

const PROBES = [
  { label: 'Santé du backend', path: HEALTH_ENDPOINTS.backend },
  { label: 'Connexion à la base de données', path: HEALTH_ENDPOINTS.database },
]

async function runProbe(label: string, path: string): Promise<ProbeResult> {
  const started = performance.now()
  try {
    const response = await apiClient.get(path)
    return {
      label,
      path,
      state: 'operational',
      httpStatus: response.status,
      durationMs: Math.round(performance.now() - started),
      body: response.data,
    }
  } catch (error) {
    const apiError = toApiError(error)
    return {
      label,
      path,
      state: apiError.isUnavailable ? 'unavailable' : 'error',
      httpStatus: apiError.status,
      durationMs: Math.round(performance.now() - started),
      body: apiError.payload ?? null,
      message: apiError.message,
    }
  }
}

/** Les requêtes sont exécutées l'une après l'autre pour mesurer chaque durée séparément. */
async function runAllProbes(): Promise<ProbeResult[]> {
  const results: ProbeResult[] = []
  for (const probe of PROBES) {
    results.push(await runProbe(probe.label, probe.path))
  }
  return results
}

export function ApiDiagnosticPage() {
  const diagnostic = useMutation({ mutationFn: runAllProbes })

  return (
    <Container className="py-12">
      <h1 className="text-3xl font-bold text-primary-900">Diagnostic de l'API</h1>
      <p className="mt-2 max-w-2xl text-muted">
        Ce test envoie de vraies requêtes au backend depuis votre navigateur et affiche les réponses reçues.
      </p>

      <Card className="mt-8 space-y-4">
        <dl className="grid gap-2 text-sm sm:grid-cols-[auto_1fr] sm:gap-x-6">
          <dt className="text-muted">URL de l'API (VITE_API_BASE_URL)</dt>
          <dd className="font-mono break-all">{appEnv.apiBaseUrl}</dd>
          <dt className="text-muted">Documentation interactive</dt>
          <dd>
            <a
              href={`${appEnv.apiBaseUrl}/docs/`}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 font-medium text-primary-700 underline"
            >
              {appEnv.apiBaseUrl}/docs/
              <ExternalLink aria-hidden="true" className="size-3.5" />
            </a>
          </dd>
        </dl>
        <Button onClick={() => diagnostic.mutate()} disabled={diagnostic.isPending}>
          <Play aria-hidden="true" className="size-4" />
          {diagnostic.isPending ? 'Test en cours…' : 'Lancer le test'}
        </Button>
      </Card>

      {diagnostic.isPending && (
        <p role="status" className="mt-6 text-muted">
          Envoi des requêtes…
        </p>
      )}

      {diagnostic.data && (
        <ul className="mt-6 space-y-4" aria-label="Résultats du diagnostic">
          {diagnostic.data.map((result) => (
            <li key={result.path}>
              <Card className="space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <h2 className="font-semibold">{result.label}</h2>
                  <ServiceStatusBadge state={result.state} />
                </div>
                <p className="font-mono text-sm text-muted">
                  GET {result.path} — HTTP {result.httpStatus ?? 'aucune réponse'} — {result.durationMs} ms
                </p>
                {result.message && <p className="text-sm text-danger">{result.message}</p>}
                {result.body !== null && (
                  <pre className="overflow-x-auto rounded-xl bg-primary-950 p-4 text-xs text-primary-50">
                    {JSON.stringify(result.body, null, 2)}
                  </pre>
                )}
              </Card>
            </li>
          ))}
        </ul>
      )}
    </Container>
  )
}
