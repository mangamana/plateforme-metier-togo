/** Variables d'environnement techniques du frontend. */

const DEFAULT_API_BASE_URL = 'http://localhost:8010/api/v1'

export const appEnv = {
  apiBaseUrl: (import.meta.env.VITE_API_BASE_URL || DEFAULT_API_BASE_URL).replace(/\/+$/, ''),
  mode: import.meta.env.MODE,
  isDevelopment: import.meta.env.DEV,
} as const
