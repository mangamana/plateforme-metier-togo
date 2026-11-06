/** API Marketplace (/api/v1/marketplace/…). Les règles (chevauchement, droits) sont appliquées par le serveur. */
import { apiClient } from '../../services/api'
import { cleanParams, type Params } from '../services/api'
import type { Listing, Page, Reservation } from '../../types/phase8'

export type ListingPayload = {
  kind: string
  title: string
  description: string
  category: number
  price: number
  rental_period?: string
  condition: string
  location?: number | null
  locality_details?: string
}

export const marketplaceApi = {
  list: (params: Params) =>
    apiClient.get<Page<Listing>>('/marketplace/listings/', { params: cleanParams(params) }).then((r) => r.data),
  mine: () => apiClient.get<Page<Listing>>('/marketplace/mine/').then((r) => r.data),
  get: (id: string) => apiClient.get<Listing>(`/marketplace/listings/${id}/`).then((r) => r.data),
  create: (payload: ListingPayload) => apiClient.post<Listing>('/marketplace/listings/', payload).then((r) => r.data),
  update: (id: string, payload: Partial<ListingPayload>) =>
    apiClient.patch<Listing>(`/marketplace/listings/${id}/`, payload).then((r) => r.data),
  action: (id: string, action: 'publish' | 'close') =>
    apiClient.post<Listing>(`/marketplace/listings/${id}/${action}/`).then((r) => r.data),
  cover: (id: string, file: File) => {
    const form = new FormData()
    form.append('image', file)
    return apiClient.post<Listing>(`/marketplace/listings/${id}/cover/`, form).then((r) => r.data)
  },
  availability: (id: string) =>
    apiClient
      .get<{ booked: { start_date: string; end_date: string }[] }>(`/marketplace/listings/${id}/availability/`)
      .then((r) => r.data.booked),
  reserve: (id: string, payload: { start_date: string; end_date: string; message: string }) =>
    apiClient.post<Reservation>(`/marketplace/listings/${id}/reservations/`, payload).then((r) => r.data),
  contact: (id: string) =>
    apiClient.post<{ conversation: string }>(`/marketplace/listings/${id}/contact/`).then((r) => r.data.conversation),
  reservations: (as: 'renter' | 'owner') =>
    apiClient.get<Page<Reservation>>('/marketplace/reservations/', { params: { as } }).then((r) => r.data),
  decide: (id: string, action: 'accept' | 'decline' | 'cancel') =>
    apiClient.post<Reservation>(`/marketplace/reservations/${id}/${action}/`).then((r) => r.data),
}
