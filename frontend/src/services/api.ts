/**
 * Client HTTP centralisé.
 *
 * Toutes les requêtes vers le backend passent par `apiClient` : l'URL de base
 * vient de VITE_API_BASE_URL et n'est jamais répétée dans les composants.
 * Toute erreur est convertie en `ApiError` avec un message compréhensible.
 *
 * Authentification : l'access token (en mémoire) est ajouté à chaque requête. Sur une
 * réponse 401 « jeton invalide », la session est renouvelée une fois via le cookie
 * httpOnly puis la requête est rejouée ; si le renouvellement échoue, la session est
 * déclarée expirée (redirection vers la connexion gérée par AuthProvider).
 */
import axios, { AxiosError, type InternalAxiosRequestConfig } from 'axios'
import { appEnv } from '../config/env'
import { getAccessToken, hasSessionHint, notifySessionExpired, refreshSession } from './session'

declare module 'axios' {
  interface AxiosRequestConfig {
    /** Ne pas tenter de renouveler la session sur une 401 (endpoints d'authentification). */
    skipAuthRefresh?: boolean
  }
}

type RetriableConfig = InternalAxiosRequestConfig & { _retried?: boolean }

const REFRESHABLE_CODES = new Set(['token_not_valid', 'not_authenticated'])

export const REQUEST_TIMEOUT_MS = 10_000

export const apiClient = axios.create({
  baseURL: appEnv.apiBaseUrl,
  timeout: REQUEST_TIMEOUT_MS,
  // Le cookie httpOnly du refresh token doit accompagner les appels /auth/.
  withCredentials: true,
  headers: { Accept: 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
})

/**
 * - network : serveur injoignable (arrêté, hors ligne, CORS refusé)
 * - timeout : pas de réponse dans le délai imparti
 * - http    : le serveur a répondu avec un code d'erreur
 * - unknown : autre erreur inattendue
 */
export type ApiErrorKind = 'network' | 'timeout' | 'http' | 'unknown'

export class ApiError extends Error {
  readonly kind: ApiErrorKind
  readonly status: number | null
  readonly code: string
  readonly fields?: Record<string, string[]>
  /** Corps brut de la réponse, utile quand l'erreur porte des données (ex. 503 de santé). */
  readonly payload?: unknown

  constructor(params: {
    kind: ApiErrorKind
    message: string
    status?: number | null
    code?: string
    fields?: Record<string, string[]>
    payload?: unknown
  }) {
    super(params.message)
    this.name = 'ApiError'
    this.kind = params.kind
    this.status = params.status ?? null
    this.code = params.code ?? params.kind
    this.fields = params.fields
    this.payload = params.payload
  }

  /** Le service n'a pas pu être joint du tout. */
  get isUnavailable(): boolean {
    return this.kind === 'network' || this.kind === 'timeout'
  }
}

type ApiErrorBody = { code?: unknown; message?: unknown; fields?: unknown }

const HTTP_MESSAGES: Record<number, string> = {
  400: 'Certaines informations ne sont pas correctes. Vérifiez et réessayez.',
  401: 'Pour continuer, connectez-vous à votre compte.',
  403: "Vous n'avez pas le droit de faire cela.",
  404: "Cette page ou cette information n'existe pas.",
  429: 'Vous allez trop vite. Attendez un moment, puis réessayez.',
  503: 'Le service est temporairement indisponible.',
}

export function toApiError(error: unknown): ApiError {
  if (error instanceof ApiError) return error

  if (axios.isAxiosError(error)) {
    const axiosError = error as AxiosError<ApiErrorBody>

    if (axiosError.code === AxiosError.ECONNABORTED || axiosError.code === AxiosError.ETIMEDOUT) {
      return new ApiError({ kind: 'timeout', message: 'Le serveur met trop de temps à répondre.' })
    }

    const response = axiosError.response
    if (!response) {
      return new ApiError({
        kind: 'network',
        message: 'Impossible de joindre le serveur. Vérifiez votre Wi-Fi ou vos données mobiles, puis réessayez.',
      })
    }

    const body = response.data
    const isStructured = typeof body === 'object' && body !== null
    const code = isStructured && typeof body.code === 'string' ? body.code : `http_${response.status}`
    const message =
      isStructured && typeof body.message === 'string'
        ? body.message
        : (HTTP_MESSAGES[response.status] ?? 'Une erreur est survenue sur le serveur.')
    const fields =
      isStructured && typeof body.fields === 'object' && body.fields !== null
        ? (body.fields as Record<string, string[]>)
        : undefined

    return new ApiError({ kind: 'http', status: response.status, code, message, fields, payload: body })
  }

  return new ApiError({ kind: 'unknown', message: 'Une erreur inattendue est survenue.' })
}

apiClient.interceptors.request.use((config) => {
  const token = getAccessToken()
  if (token && !config.headers.Authorization) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

apiClient.interceptors.response.use(
  (response) => response,
  async (error: unknown) => {
    const apiError = toApiError(error)
    const config = (axios.isAxiosError(error) ? error.config : undefined) as RetriableConfig | undefined

    const canRefresh =
      apiError.status === 401 &&
      REFRESHABLE_CODES.has(apiError.code) &&
      config !== undefined &&
      !config.skipAuthRefresh &&
      !config._retried &&
      (getAccessToken() !== null || hasSessionHint())

    if (!canRefresh) return Promise.reject(apiError)

    try {
      const session = await refreshSession()
      config._retried = true
      config.headers.Authorization = `Bearer ${session.access}`
      return apiClient.request(config)
    } catch {
      notifySessionExpired()
      return Promise.reject(
        new ApiError({
          kind: 'http',
          status: 401,
          code: 'session_expired',
          message: 'Votre session a expiré. Veuillez vous reconnecter.',
        }),
      )
    }
  },
)
