import { AxiosError, type AxiosResponse, type InternalAxiosRequestConfig } from 'axios'
import { describe, expect, it } from 'vitest'
import { fakeApi, healthyBackend } from '../test/fakeApi'
import { ApiError, apiClient, toApiError } from './api'

const config = { headers: {} } as InternalAxiosRequestConfig

function httpError(status: number, data: unknown) {
  const response = { status, data, statusText: '', headers: {}, config } as AxiosResponse
  return new AxiosError('fail', AxiosError.ERR_BAD_RESPONSE, config, {}, response)
}

describe('toApiError', () => {
  it('identifie un serveur injoignable', () => {
    const error = toApiError(new AxiosError('Network Error', AxiosError.ERR_NETWORK, config, {}))
    expect(error.kind).toBe('network')
    expect(error.isUnavailable).toBe(true)
    expect(error.status).toBeNull()
  })

  it('identifie un délai dépassé', () => {
    const error = toApiError(new AxiosError('timeout', AxiosError.ECONNABORTED, config, {}))
    expect(error.kind).toBe('timeout')
    expect(error.isUnavailable).toBe(true)
  })

  it("reprend le format d'erreur du backend", () => {
    const error = toApiError(
      httpError(400, { code: 'validation_error', message: 'Champs invalides.', fields: { phone: ['Requis.'] } }),
    )
    expect(error.kind).toBe('http')
    expect(error.status).toBe(400)
    expect(error.code).toBe('validation_error')
    expect(error.message).toBe('Champs invalides.')
    expect(error.fields).toEqual({ phone: ['Requis.'] })
  })

  it('fournit un message lisible si le corps est inattendu', () => {
    const error = toApiError(httpError(503, '<html>Bad gateway</html>'))
    expect(error.code).toBe('http_503')
    expect(error.message).toBe('Le service est temporairement indisponible.')
    expect(error.isUnavailable).toBe(false)
  })

  it('gère les erreurs non HTTP', () => {
    expect(toApiError(new Error('boom')).kind).toBe('unknown')
  })
})

describe('apiClient', () => {
  it("utilise l'URL de base configurée", () => {
    expect(apiClient.defaults.baseURL).toMatch(/\/api\/v1$/)
  })

  it('convertit les erreurs via son intercepteur', async () => {
    fakeApi({ '/health/': { network: true } })
    await expect(apiClient.get('/health/')).rejects.toBeInstanceOf(ApiError)
  })

  it('renvoie les données en cas de succès', async () => {
    fakeApi({ '/health/': healthyBackend })
    const { data } = await apiClient.get('/health/')
    expect(data.status).toBe('ok')
  })
})
