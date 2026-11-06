/** API Emploi et missions : catalogues, offres, candidatures, entretiens, disponibilité. */
import { useQuery } from '@tanstack/react-query'
import { apiClient } from '../../services/api'
import { cleanParams, type Params } from '../services/api'
import type {
  AvailabilityStatus,
  AvailableProfessional,
  Interview,
  JobApplication,
  ManagedOpportunity,
  OpportunityCard,
  OpportunityDetail,
  OpportunityKind,
  Page,
  RecruiterApplication,
  RecruiterPage,
  RecruitmentStats,
} from '../../types/jobs'

export type OfferPayload = {
  opportunity_type: string
  title: string
  description: string
  category: number
  profession: number | null
  skills: number[]
  positions: number
  experience: string
  qualifications: string
  compensation_min: number | null
  compensation_max: number | null
  compensation_period: string
  work_period: string
  start_date: string | null
  end_date: string | null
  start_time: string | null
  end_time: string | null
  estimated_duration: string
  application_deadline: string | null
  work_mode: string
  location: number | null
  locality_details: string
  address_details: string
  conditions: string
  selection_process: string
  is_urgent: boolean
  as_organization?: boolean
}

export type InterviewPayload = {
  application: string
  scheduled_at: string
  duration_minutes: number | null
  mode: string
  location_or_link: string
  message: string
}

const prefix = (kind: OpportunityKind) => (kind === 'JOB' ? '/jobs' : '/missions')
const applicationsPrefix = (kind: OpportunityKind) => (kind === 'JOB' ? '/job-applications' : '/mission-applications')
const get = <R>(url: string, params?: Params) =>
  apiClient.get<R>(url, { params: params ? cleanParams(params) : undefined }).then((r) => r.data)

export const jobsApi = {
  catalog: (kind: OpportunityKind, params: Params) => get<Page<OpportunityCard>>(`${prefix(kind)}/`, params),
  detail: (id: string) => get<OpportunityDetail>(`/jobs/${id}/`),
  managed: (id: string) => get<ManagedOpportunity>(`/jobs/${id}/`),
  mine: (params: Params = {}) => get<Page<ManagedOpportunity>>('/jobs/mine/', params),
  stats: () => get<RecruitmentStats>('/jobs/mine/stats/'),
  create: (payload: OfferPayload) => {
    const mission = ['TEMPORARY_MISSION', 'DAILY_MISSION', 'CASUAL', 'ONE_OFF_SERVICE'].includes(payload.opportunity_type)
    return apiClient.post<ManagedOpportunity>(`${mission ? '/missions' : '/jobs'}/`, payload).then((r) => r.data)
  },
  update: (id: string, payload: Partial<OfferPayload>) =>
    apiClient.patch<ManagedOpportunity>(`/jobs/${id}/`, payload).then((r) => r.data),
  remove: (id: string) => apiClient.delete(`/jobs/${id}/`).then(() => undefined),
  action: (id: string, name: 'publish' | 'suspend' | 'resume' | 'fill' | 'cancel' | 'archive', body: object = {}) =>
    apiClient.post<ManagedOpportunity>(`/jobs/${id}/${name}/`, body).then((r) => r.data),

  applications: (id: string, params: Params = {}) => get<RecruiterApplication[]>(`/jobs/${id}/applications/`, params),
  apply: (id: string, message: string, cv: File | null) => {
    if (!cv) return apiClient.post<JobApplication>(`/jobs/${id}/applications/`, { message }).then((r) => r.data)
    const data = new FormData()
    data.append('message', message)
    data.append('cv', cv)
    return apiClient.post<JobApplication>(`/jobs/${id}/applications/`, data).then((r) => r.data)
  },
  myApplications: (kind?: OpportunityKind, params: Params = {}) =>
    get<Page<JobApplication>>(`${kind ? applicationsPrefix(kind) : '/job-applications'}/`, params),
  application: (id: string) => get<RecruiterApplication>(`/job-applications/${id}/`),
  applicationAction: (id: string, action: string, message = '') =>
    apiClient.post<RecruiterApplication>(`/job-applications/${id}/${action}/`, { message }).then((r) => r.data),
  setNote: (id: string, recruiter_note: string) =>
    apiClient.patch<RecruiterApplication>(`/job-applications/${id}/note/`, { recruiter_note }).then((r) => r.data),

  interviews: (role: 'candidate' | 'recruiter', params: Params = {}) =>
    get<Page<Interview>>('/interviews/', { role, ...params }),
  proposeInterview: (payload: InterviewPayload) => apiClient.post<Interview>('/interviews/', payload).then((r) => r.data),
  respondInterview: (id: string, action: 'accept' | 'decline' | 'change', message = '') =>
    apiClient.post<Interview>(`/interviews/${id}/respond/`, { action, message }).then((r) => r.data),
  cancelInterview: (id: string) => apiClient.post<Interview>(`/interviews/${id}/cancel/`).then((r) => r.data),

  availability: () =>
    get<{ availability_status: AvailabilityStatus; availability_message: string; available_from: string | null }>('/availability/'),
  saveAvailability: (payload: { availability_status: string; availability_message: string; available_from: string | null }) =>
    apiClient.put('/availability/', payload).then((r) => r.data),
  professionals: (params: Params) => get<Page<AvailableProfessional>>('/availability/professionals/', params),
  recruiter: (slug: string) => get<RecruiterPage>(`/recruiters/${slug}/`),
  startConversation: (jobApplication: string) =>
    apiClient.post<{ id: string }>('/conversations/', { job_application: jobApplication }).then((r) => r.data),
}

export const useOfferDetail = (id: string | undefined) =>
  useQuery({ queryKey: ['jobs', 'detail', id], queryFn: () => jobsApi.detail(id as string), enabled: Boolean(id) })

export const useManagedOffer = (id: string | undefined) =>
  useQuery({ queryKey: ['jobs', 'managed', id], queryFn: () => jobsApi.managed(id as string), enabled: Boolean(id) })
