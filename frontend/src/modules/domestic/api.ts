/** API Aide à domicile (/api/v1/domestic/…). Le numéro n'est renvoyé qu'aux membres vérifiés. */
import { apiClient } from '../../services/api'
import { cleanParams, type Params } from '../services/api'
import type { DomesticOffer, Page } from '../../types/phase9'

export type OfferPayload = {
  provider_type: string
  display_name: string
  services: string[]
  description: string
  experience_years: number
  availability: string
  expected_pay: number | null
  pay_period: string
  location: number | null
  neighborhood: string
  languages: string
  contact_phone: string
  has_whatsapp: boolean
}

export const domesticApi = {
  services: () => apiClient.get<{ code: string; label: string }[]>('/domestic/services/').then((r) => r.data),
  list: (params: Params) =>
    apiClient.get<Page<DomesticOffer>>('/domestic/offers/', { params: cleanParams(params) }).then((r) => r.data),
  get: (id: string) => apiClient.get<DomesticOffer>(`/domestic/offers/${id}/`).then((r) => r.data),
  mine: () => apiClient.get<DomesticOffer | null>('/domestic/offers/mine/').then((r) => r.data),
  save: (payload: Partial<OfferPayload>) =>
    apiClient.put<DomesticOffer>('/domestic/offers/mine/', payload).then((r) => r.data),
  publish: (consent: boolean) =>
    apiClient.post<DomesticOffer>('/domestic/offers/mine/publish/', { consent }).then((r) => r.data),
  pause: () => apiClient.post<DomesticOffer>('/domestic/offers/mine/pause/').then((r) => r.data),
  withdraw: () => apiClient.delete('/domestic/offers/mine/').then(() => undefined),
}
