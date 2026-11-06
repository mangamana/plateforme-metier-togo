/** Réponses des endpoints techniques /health/ (voir backend apps/core/views.py). */

export type HealthResponse = {
  status: 'ok'
  service: string
  api_version: string
  environment: string
  timestamp: string
}

export type DatabaseHealthResponse = {
  status: 'ok'
  database: 'reachable'
  engine: string
  latency_ms: number
  extensions: Record<string, boolean>
}
