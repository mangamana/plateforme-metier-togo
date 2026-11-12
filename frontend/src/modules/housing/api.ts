/** API Logements (/api/v1/housing/…). Les règles (créneaux, adresse privée, droits) sont appliquées par le serveur. */
import { apiClient } from '../../services/api'
import { cleanParams, type Params } from '../services/api'
import type { Page, Property, Visit } from '../../types/phase9'

export type PropertyPayload = {
  offer: string
  property_type: string
  title: string
  description: string
  price: number
  deposit_months?: number
  bedrooms?: number
  bathrooms?: number
  surface_m2?: number | null
  furnished?: boolean
  has_water?: boolean
  has_electricity?: boolean
  location?: number | null
  neighborhood?: string
  address_details?: string
}

export const housingApi = {
  list: (params: Params) =>
    apiClient.get<Page<Property>>('/housing/properties/', { params: cleanParams(params) }).then((r) => r.data),
  mine: () => apiClient.get<Page<Property>>('/housing/mine/').then((r) => r.data),
  get: (id: string) => apiClient.get<Property>(`/housing/properties/${id}/`).then((r) => r.data),
  create: (payload: PropertyPayload) => apiClient.post<Property>('/housing/properties/', payload).then((r) => r.data),
  update: (id: string, payload: Partial<PropertyPayload>) =>
    apiClient.patch<Property>(`/housing/properties/${id}/`, payload).then((r) => r.data),
  action: (id: string, action: 'publish' | 'close') =>
    apiClient.post<Property>(`/housing/properties/${id}/${action}/`).then((r) => r.data),
  addPhoto: (id: string, file: File) => {
    const form = new FormData()
    form.append('image', file)
    return apiClient.post<Property>(`/housing/properties/${id}/photos/`, form).then((r) => r.data)
  },
  removePhoto: (id: string, photoId: string) =>
    apiClient.delete<Property>(`/housing/properties/${id}/photos/${photoId}/`).then((r) => r.data),
  requestVisit: (id: string, payload: { scheduled_at: string; message: string }) =>
    apiClient.post<Visit>(`/housing/properties/${id}/visits/`, payload).then((r) => r.data),
  contact: (id: string) =>
    apiClient.post<{ conversation: string }>(`/housing/properties/${id}/contact/`).then((r) => r.data.conversation),
  visits: (as: 'visitor' | 'owner') =>
    apiClient.get<Page<Visit>>('/housing/visits/', { params: { as } }).then((r) => r.data),
  decide: (id: string, action: 'accept' | 'decline' | 'cancel', note = '') =>
    apiClient.post<Visit>(`/housing/visits/${id}/${action}/`, { note }).then((r) => r.data),
}
