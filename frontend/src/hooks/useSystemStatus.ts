import { useQuery } from '@tanstack/react-query'
import { ApiError } from '../services/api'
import { fetchBackendHealth, fetchDatabaseHealth } from '../services/health'

export const STATUS_REFRESH_MS = 30_000

export const systemStatusKeys = {
  all: ['system-status'] as const,
  backend: ['system-status', 'backend'] as const,
  database: ['system-status', 'database'] as const,
}

/** État affiché : jamais « opérationnel » sans réponse réelle du serveur. */
export type ServiceState = 'loading' | 'operational' | 'error' | 'unavailable'

export function toServiceState(query: { isPending: boolean; isError: boolean; error: unknown }): ServiceState {
  if (query.isPending) return 'loading'
  if (query.isError) {
    return query.error instanceof ApiError && query.error.isUnavailable ? 'unavailable' : 'error'
  }
  return 'operational'
}

export function useBackendHealth() {
  return useQuery({
    queryKey: systemStatusKeys.backend,
    queryFn: fetchBackendHealth,
    refetchInterval: STATUS_REFRESH_MS,
  })
}

export function useDatabaseHealth() {
  return useQuery({
    queryKey: systemStatusKeys.database,
    queryFn: fetchDatabaseHealth,
    refetchInterval: STATUS_REFRESH_MS,
  })
}
