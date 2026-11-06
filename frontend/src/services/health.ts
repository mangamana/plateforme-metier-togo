import type { DatabaseHealthResponse, HealthResponse } from '../types/health'
import { apiClient } from './api'

export const HEALTH_ENDPOINTS = {
  backend: '/health/',
  database: '/health/db/',
} as const

export async function fetchBackendHealth(): Promise<HealthResponse> {
  const { data } = await apiClient.get<HealthResponse>(HEALTH_ENDPOINTS.backend)
  return data
}

export async function fetchDatabaseHealth(): Promise<DatabaseHealthResponse> {
  const { data } = await apiClient.get<DatabaseHealthResponse>(HEALTH_ENDPOINTS.database)
  return data
}
