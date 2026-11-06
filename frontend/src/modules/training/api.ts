/** API Formation : catalogue, gestion, candidatures, suivi, compétences, attestations, centres. */
import { useQuery } from '@tanstack/react-query'
import { apiClient } from '../../services/api'
import { cleanParams, type Params } from '../services/api'
import type {
  AcquiredSkill,
  Application,
  Center,
  CenterMember,
  Certificate,
  CertificateVerification,
  ManagedTraining,
  ManagerApplication,
  Page,
  TrainerPublic,
  TrainingCard,
  TrainingCategory,
  TrainingDetail,
  TrainingModule,
  TrainingProgress,
  TrainingSession,
  TrainingStats,
} from '../../types/training'

export type TrainingPayload = {
  title: string
  description: string
  category: number
  profession: number | null
  skills: number[]
  objectives: string
  level: string
  prerequisites: string
  duration_label: string
  duration_hours: number | null
  training_type: string
  modality: string
  price: number
  capacity: number
  registration_deadline: string | null
  start_date: string | null
  end_date: string | null
  program: string
  address: string
  location: number | null
  locality_details: string
  conditions: string
  as_center?: boolean
  trainer?: string
}

export type ApplicationPayload = { motivation: string; experience: string; availability_note: string }

const T = '/trainings'

const get = <R>(url: string, params?: Params) =>
  apiClient.get<R>(url, { params: params ? cleanParams(params) : undefined }).then((r) => r.data)

export const trainingApi = {
  catalog: (params: Params) => get<Page<TrainingCard>>(`${T}/`, params),
  categories: () => get<TrainingCategory[]>(`${T}/categories/`),
  detail: (id: string) => get<TrainingDetail>(`${T}/${id}/`),
  managed: (id: string) => get<ManagedTraining>(`${T}/${id}/`),
  mine: (params: Params = {}) => get<Page<ManagedTraining>>(`${T}/mine/`, params),
  stats: () => get<TrainingStats>(`${T}/mine/stats/`),
  create: (payload: TrainingPayload) => apiClient.post<ManagedTraining>(`${T}/`, payload).then((r) => r.data),
  update: (id: string, payload: Partial<TrainingPayload>) =>
    apiClient.patch<ManagedTraining>(`${T}/${id}/`, payload).then((r) => r.data),
  remove: (id: string) => apiClient.delete(`${T}/${id}/`).then(() => undefined),
  action: (id: string, name: 'publish' | 'suspend' | 'archive' | 'cancel' | 'start' | 'complete', body: object = {}) =>
    apiClient.post<ManagedTraining>(`${T}/${id}/${name}/`, body).then((r) => r.data),
  uploadCover: (id: string, file: File) => {
    const data = new FormData()
    data.append('file', file)
    return apiClient.post<ManagedTraining>(`${T}/${id}/image/`, data).then((r) => r.data)
  },
  report: (id: string, payload: { reason: string; details: string }) =>
    apiClient.post(`${T}/${id}/report/`, payload).then(() => undefined),

  applications: (id: string, status = '') => get<ManagerApplication[]>(`${T}/${id}/applications/`, { status }),
  apply: (id: string, payload: ApplicationPayload) =>
    apiClient.post<Application>(`${T}/${id}/applications/`, payload).then((r) => r.data),
  myApplications: (params: Params = {}) => get<Page<Application>>('/training-applications/', params),
  application: (id: string) => get<ManagerApplication>(`/training-applications/${id}/`),
  applicationAction: (id: string, action: string, body: object = {}) =>
    apiClient.post<ManagerApplication>(`/training-applications/${id}/${action}/`, body).then((r) => r.data),
  setRemarks: (id: string, trainer_remarks: string) =>
    apiClient.patch<ManagerApplication>(`/training-applications/${id}/remarks/`, { trainer_remarks }).then((r) => r.data),

  modules: (id: string) => get<TrainingModule[]>(`${T}/${id}/modules/`),
  createModule: (id: string, payload: Partial<TrainingModule>) =>
    apiClient.post<TrainingModule>(`${T}/${id}/modules/`, payload).then((r) => r.data),
  updateModule: (id: string, payload: Partial<TrainingModule>) =>
    apiClient.patch<TrainingModule>(`/training-modules/${id}/`, payload).then((r) => r.data),
  deleteModule: (id: string) => apiClient.delete(`/training-modules/${id}/`).then(() => undefined),
  reorderModules: (id: string, ids: string[]) =>
    apiClient.post<TrainingModule[]>(`${T}/${id}/modules/reorder/`, { ids }).then((r) => r.data),
  completeModuleForAll: (id: string) =>
    apiClient.post<{ updated: number }>(`/training-modules/${id}/complete/`).then((r) => r.data),
  progress: (application: string) =>
    get<{ progress: TrainingProgress; modules: TrainingModule[]; attendance: ManagerApplication['attendance'] }>(
      '/training-progress/',
      { application },
    ),
  markModule: (application: string, module: string, completed: boolean) =>
    apiClient
      .post<{ progress: TrainingProgress }>('/training-progress/', { application, module, completed })
      .then((r) => r.data),

  sessions: (id: string) => get<TrainingSession[]>(`${T}/${id}/sessions/`),
  createSession: (id: string, payload: Partial<TrainingSession>) =>
    apiClient.post<TrainingSession>(`${T}/${id}/sessions/`, payload).then((r) => r.data),
  attendance: (session: string) =>
    get<{ results: { application: string; learner: string; status: string; note: string }[] }>(
      '/training-attendance/',
      { session },
    ),
  saveAttendance: (session: string, records: { application: string; status: string }[]) =>
    apiClient.post<{ saved: number }>('/training-attendance/', { session, records }).then((r) => r.data),

  completeApplication: (id: string, skills: { skill: number; level: string }[]) =>
    apiClient.post<ManagerApplication>(`/training-applications/${id}/complete/`, { skills }).then((r) => r.data),
  acquiredSkills: () => get<AcquiredSkill[]>('/acquired-skills/'),
  setSkillVisibility: (id: number, is_public: boolean) =>
    apiClient.patch<AcquiredSkill>(`/acquired-skills/${id}/`, { is_public }).then((r) => r.data),

  certificates: () => get<Certificate[]>('/training-certificates/'),
  issueCertificate: (application: string) =>
    apiClient.post<Certificate>('/training-certificates/', { application }).then((r) => r.data),
  verifyCertificate: (code: string) =>
    get<CertificateVerification>(`/training-certificates/verify/${encodeURIComponent(code.trim())}/`),

  centers: (params: Params = {}) => get<Page<Center>>('/training-centers/', params),
  center: (slug: string) => get<Center>(`/training-centers/${slug}/`),
  myCenter: () => get<{ center: Center; stats: TrainingStats; members: CenterMember[] }>('/training-centers/me/'),
  inviteTrainer: (phone_number: string) =>
    apiClient.post<{ detail: string }>('/training-centers/me/trainers/', { phone_number }).then((r) => r.data),
  removeTrainer: (id: string) => apiClient.delete(`/training-centers/me/trainers/${id}/`).then(() => undefined),
  invitations: () => get<CenterMember[]>('/training-invitations/'),
  respondInvitation: (id: string, accept: boolean) =>
    apiClient.post<CenterMember>(`/training-invitations/${id}/${accept ? 'accept' : 'decline'}/`).then((r) => r.data),
  trainer: (id: string) => get<TrainerPublic>(`/trainers/${id}/`),
}

export const useTrainingCategories = () =>
  useQuery({ queryKey: ['training', 'categories'], queryFn: trainingApi.categories, staleTime: 10 * 60_000 })

export const useTrainingDetail = (id: string | undefined) =>
  useQuery({ queryKey: ['training', 'detail', id], queryFn: () => trainingApi.detail(id as string), enabled: Boolean(id) })

export const useManagedTraining = (id: string | undefined) =>
  useQuery({ queryKey: ['training', 'managed', id], queryFn: () => trainingApi.managed(id as string), enabled: Boolean(id) })
