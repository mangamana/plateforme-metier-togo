import { AxiosError, type AxiosAdapter, type AxiosResponse, type InternalAxiosRequestConfig } from 'axios'
import { afterEach } from 'vitest'
import { apiClient } from '../services/api'
import { clearSession, sessionHttp } from '../services/session'

/**
 * Remplace le transport HTTP d'axios pendant un test (client principal ET client de session).
 * Toute la chaîne réelle (client, intercepteurs, renouvellement de session, normalisation
 * des erreurs) est conservée.
 *
 * Clés de route : « /auth/me/ » (toute méthode) ou « POST /auth/login/ » (méthode précise).
 * Une réponse peut être une fonction recevant la requête (réponses successives, contrôle du corps).
 */
type StaticReply = { status: number; data?: unknown } | { network: true } | { timeout: true } | { pending: true }
type Reply = StaticReply | ((request: RecordedRequest) => StaticReply)
type Routes = Record<string, Reply>

export type RecordedRequest = {
  method: string
  url: string
  data: unknown
  headers: Record<string, unknown>
  params?: Record<string, unknown>
}

const originalAdapters = { api: apiClient.defaults.adapter, session: sessionHttp.defaults.adapter }

export const requests: RecordedRequest[] = []

afterEach(() => {
  apiClient.defaults.adapter = originalAdapters.api
  sessionHttp.defaults.adapter = originalAdapters.session
  requests.length = 0
  clearSession()
})

function resolveReply(routes: Routes, request: RecordedRequest): StaticReply {
  const reply = routes[`${request.method} ${request.url}`] ?? routes[request.url]
  if (!reply) return { status: 404, data: { code: 'not_found', message: 'Introuvable.' } }
  return typeof reply === 'function' ? reply(request) : reply
}

export function fakeApi(routes: Routes) {
  const adapter: AxiosAdapter = async (config: InternalAxiosRequestConfig) => {
    const request: RecordedRequest = {
      method: (config.method ?? 'get').toUpperCase(),
      url: config.url ?? '',
      data: typeof config.data === 'string' ? JSON.parse(config.data) : config.data,
      headers: { ...config.headers },
      params: config.params,
    }
    requests.push(request)
    const reply = resolveReply(routes, request)

    if ('network' in reply) throw new AxiosError('Network Error', AxiosError.ERR_NETWORK, config, {})
    if ('pending' in reply) return new Promise<AxiosResponse>(() => {})
    if ('timeout' in reply) throw new AxiosError('timeout', AxiosError.ECONNABORTED, config, {})

    const response: AxiosResponse = {
      data: reply.data ?? '',
      status: reply.status,
      statusText: String(reply.status),
      headers: {},
      config,
    }
    if (reply.status >= 400) {
      throw new AxiosError('Request failed', AxiosError.ERR_BAD_RESPONSE, config, {}, response)
    }
    return response
  }
  apiClient.defaults.adapter = adapter
  sessionHttp.defaults.adapter = adapter
}

export const healthyBackend = {
  status: 200,
  data: {
    status: 'ok',
    service: 'backend',
    api_version: 'v1',
    environment: 'test',
    timestamp: '2026-10-31T10:00:00Z',
  },
}

export const healthyDatabase = {
  status: 200,
  data: {
    status: 'ok',
    database: 'reachable',
    engine: 'postgresql',
    latency_ms: 3.2,
    extensions: { postgis: true, pg_trgm: true, unaccent: true },
  },
}
