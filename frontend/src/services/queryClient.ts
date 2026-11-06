import { QueryClient } from '@tanstack/react-query'
import { ApiError } from './api'

/** Pas de nouvel essai sur les erreurs client (4xx) : elles ne se corrigent pas seules. */
function shouldRetry(failureCount: number, error: unknown): boolean {
  if (error instanceof ApiError && error.status !== null && error.status < 500) return false
  return failureCount < 1
}

export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        retry: shouldRetry,
        staleTime: 30_000,
        refetchOnWindowFocus: false,
      },
    },
  })
}
