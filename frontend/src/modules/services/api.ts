/** Demandes de services, propositions, avis (API /service-requests/, /proposals/, /reviews/). */
import { useQuery } from '@tanstack/react-query'
import { apiClient } from '../../services/api'
import type {
  ClientRequest,
  Page,
  ProRequest,
  Proposal,
  RequestEvent,
  Review,
  ReviewsPage,
} from '../../types/services'

export type Params = Record<string, string | number | boolean | undefined | null>

/** Retire les paramètres vides pour ne pas envoyer `?q=&region=`. */
export function cleanParams(params: Params): Record<string, string | number | boolean> {
  return Object.fromEntries(Object.entries(params).filter(([, value]) => value !== '' && value != null)) as Record<
    string,
    string | number | boolean
  >
}

export type RequestPayload = {
  title: string
  description: string
  category: number
  profession: number | null
  specialty: number | null
  location: number | null
  location_text: string
  address_details: string
  budget_min: number | null
  budget_max: number | null
  desired_date: string | null
  urgency: string
}

export type ProposalPayload = {
  description: string
  amount: number
  delay_days: number
  available_from: string | null
  conditions: string
  valid_until: string | null
}

const REQUESTS = '/service-requests'

export const requestsApi = {
  mine: (params: Params = {}) =>
    apiClient.get<Page<ClientRequest>>(`${REQUESTS}/`, { params: cleanParams(params) }).then((r) => r.data),
  available: (params: Params = {}) =>
    apiClient.get<Page<ProRequest>>(`${REQUESTS}/available/`, { params: cleanParams(params) }).then((r) => r.data),
  get: <T = ClientRequest | ProRequest>(id: string) => apiClient.get<T>(`${REQUESTS}/${id}/`).then((r) => r.data),
  create: (payload: RequestPayload) => apiClient.post<ClientRequest>(`${REQUESTS}/`, payload).then((r) => r.data),
  update: (id: string, payload: Partial<RequestPayload>) =>
    apiClient.patch<ClientRequest>(`${REQUESTS}/${id}/`, payload).then((r) => r.data),
  remove: (id: string) => apiClient.delete(`${REQUESTS}/${id}/`).then(() => undefined),
  action: (id: string, name: 'publish' | 'cancel' | 'start' | 'complete', body: object = {}) =>
    apiClient.post<ClientRequest | ProRequest>(`${REQUESTS}/${id}/${name}/`, body).then((r) => r.data),
  events: (id: string) => apiClient.get<RequestEvent[]>(`${REQUESTS}/${id}/events/`).then((r) => r.data),
  upload: (id: string, file: File) => {
    const data = new FormData()
    data.append('file', file)
    return apiClient.post(`${REQUESTS}/${id}/attachments/`, data).then((r) => r.data)
  },
  removeAttachment: (id: string, attachmentId: string) =>
    apiClient.delete(`${REQUESTS}/${id}/attachments/${attachmentId}/`).then(() => undefined),
}

export const proposalsApi = {
  list: (params: Params = {}) =>
    apiClient.get<Page<Proposal>>('/proposals/', { params: cleanParams(params) }).then((r) => r.data),
  get: (id: string) => apiClient.get<Proposal>(`/proposals/${id}/`).then((r) => r.data),
  create: (request: string, payload: ProposalPayload) =>
    apiClient.post<Proposal>('/proposals/', { request, ...payload }).then((r) => r.data),
  update: (id: string, payload: Partial<ProposalPayload>) =>
    apiClient.patch<Proposal>(`/proposals/${id}/`, payload).then((r) => r.data),
  decide: (id: string, action: 'accept' | 'reject' | 'withdraw', note = '') =>
    apiClient.post<Proposal>(`/proposals/${id}/${action}/`, { note }).then((r) => r.data),
  upload: (id: string, file: File) => {
    const data = new FormData()
    data.append('file', file)
    return apiClient.post<Proposal>(`/proposals/${id}/attachment/`, data).then((r) => r.data)
  },
}

export const reviewsApi = {
  list: (params: Params = {}) =>
    apiClient.get<Page<Review>>('/reviews/', { params: cleanParams(params) }).then((r) => r.data),
  get: (id: string) => apiClient.get<Review>(`/reviews/${id}/`).then((r) => r.data),
  create: (payload: object) => apiClient.post<Review>('/reviews/', payload).then((r) => r.data),
  reply: (id: string, reply: string) => apiClient.post<Review>(`/reviews/${id}/reply/`, { reply }).then((r) => r.data),
  report: (id: string, payload: { reason: string; details: string }) =>
    apiClient.post(`/reviews/${id}/report/`, payload).then(() => undefined),
  forProfile: (slug: string, params: Params = {}) =>
    apiClient.get<ReviewsPage>(`/profiles/${slug}/reviews/`, { params: cleanParams(params) }).then((r) => r.data),
}

export const useClientRequests = (params: Params) =>
  useQuery({ queryKey: ['requests', 'mine', params], queryFn: () => requestsApi.mine(params) })

export const useAvailableRequests = (params: Params) =>
  useQuery({ queryKey: ['requests', 'available', params], queryFn: () => requestsApi.available(params) })

export const useRequest = <T = ClientRequest | ProRequest>(id: string | undefined) =>
  useQuery({ queryKey: ['requests', 'detail', id], queryFn: () => requestsApi.get<T>(id as string), enabled: Boolean(id) })

export const useProposals = (params: Params, enabled = true) =>
  useQuery({ queryKey: ['proposals', params], queryFn: () => proposalsApi.list(params), enabled })
