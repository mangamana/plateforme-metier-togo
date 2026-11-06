/**
 * Session côté navigateur.
 *
 * - L'access token (courte durée) est gardé UNIQUEMENT en mémoire : jamais dans
 *   localStorage, il disparaît à la fermeture de l'onglet.
 * - Le refresh token est dans un cookie httpOnly géré par le navigateur, illisible ici.
 * - `SESSION_HINT_KEY` (localStorage) ne contient aucun secret : il indique seulement
 *   qu'une session a été ouverte, pour éviter un appel inutile au chargement.
 */
import axios from 'axios'
import { appEnv } from '../config/env'
import type { SessionResponse } from '../types/auth'

const SESSION_HINT_KEY = 'pmt_session_hint'

let accessToken: string | null = null
let refreshInFlight: Promise<SessionResponse> | null = null
const expiredListeners = new Set<() => void>()

export function getAccessToken(): string | null {
  return accessToken
}

export function setAccessToken(token: string | null): void {
  accessToken = token
}

function safeStorage(action: (storage: Storage) => void): void {
  try {
    action(window.localStorage)
  } catch {
    // Stockage indisponible (navigation privée) : sans conséquence, la session reste en mémoire.
  }
}

export function setSessionHint(active: boolean): void {
  safeStorage((storage) => (active ? storage.setItem(SESSION_HINT_KEY, '1') : storage.removeItem(SESSION_HINT_KEY)))
}

export function hasSessionHint(): boolean {
  let hint = false
  safeStorage((storage) => {
    hint = storage.getItem(SESSION_HINT_KEY) === '1'
  })
  return hint
}

export function clearSession(): void {
  accessToken = null
  setSessionHint(false)
}

/** Client sans intercepteurs : évite toute boucle lors du renouvellement. */
export const sessionHttp = axios.create({
  baseURL: appEnv.apiBaseUrl,
  timeout: 10_000,
  withCredentials: true,
  headers: { Accept: 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
})

/**
 * Renouvelle la session via le cookie httpOnly. Les appels simultanés partagent
 * la même requête (un refresh token ne peut servir qu'une fois : rotation).
 */
export function refreshSession(): Promise<SessionResponse> {
  if (!refreshInFlight) {
    refreshInFlight = sessionHttp
      .post<SessionResponse>('/auth/refresh/')
      .then(({ data }) => {
        setAccessToken(data.access)
        setSessionHint(true)
        return data
      })
      .finally(() => {
        refreshInFlight = null
      })
  }
  return refreshInFlight
}

export function onSessionExpired(listener: () => void): () => void {
  expiredListeners.add(listener)
  return () => expiredListeners.delete(listener)
}

export function notifySessionExpired(): void {
  clearSession()
  expiredListeners.forEach((listener) => listener())
}
