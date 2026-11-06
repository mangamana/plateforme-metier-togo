/** API du profil professionnel de l'utilisateur connecté (/profiles/me/…). */
import { useQuery } from '@tanstack/react-query'
import { ApiError, apiClient } from '../../services/api'
import type {
  Experience,
  Id,
  PortfolioItem,
  PortfolioMedia,
  ProfessionalProfile,
  ProfessionalSkill,
  ProfileLanguage,
  PublicProfile,
  Qualification,
  ServiceArea,
} from '../../types/profile'

const ME = '/profiles/me'

function form(fields: Record<string, string | Blob>): FormData {
  const data = new FormData()
  for (const [key, value] of Object.entries(fields)) data.append(key, value)
  return data
}

/** Ressource « liste » rattachée à mon profil (compétences, expériences…). */
function collection<T>(path: string) {
  return {
    list: () => apiClient.get<T[]>(`${ME}/${path}/`).then((r) => r.data),
    create: (payload: object) => apiClient.post<T>(`${ME}/${path}/`, payload).then((r) => r.data),
    update: (id: Id, payload: object) => apiClient.patch<T>(`${ME}/${path}/${id}/`, payload).then((r) => r.data),
    remove: (id: Id) => apiClient.delete(`${ME}/${path}/${id}/`).then(() => undefined),
  }
}

export const professionalApi = {
  me: () => apiClient.get<ProfessionalProfile>(`${ME}/`).then((r) => r.data),
  create: () => apiClient.post<ProfessionalProfile>('/profiles/').then((r) => r.data),
  update: (payload: object) => apiClient.patch<ProfessionalProfile>(`${ME}/`, payload).then((r) => r.data),
  publish: () => apiClient.post<ProfessionalProfile>(`${ME}/publish/`).then((r) => r.data),
  unpublish: () => apiClient.post<ProfessionalProfile>(`${ME}/unpublish/`).then((r) => r.data),
  preview: () => apiClient.get<PublicProfile>(`${ME}/preview/`).then((r) => r.data),
  uploadPhoto: (kind: 'profile' | 'cover', file: Blob, name: string) =>
    apiClient
      .post<ProfessionalProfile>(`${ME}/photos/`, form({ kind, file: new File([file], name, { type: file.type }) }))
      .then((r) => r.data),
  removePhoto: (kind: 'profile' | 'cover') =>
    apiClient.delete<ProfessionalProfile>(`${ME}/photos/${kind}/`).then((r) => r.data),
  updateAvailability: (payload: { availability_status: string; availability_message: string }) =>
    apiClient.patch<ProfessionalProfile>(`${ME}/availability/`, payload).then((r) => r.data),

  skills: collection<ProfessionalSkill>('skills'),
  experiences: collection<Experience>('experiences'),
  qualifications: collection<Qualification>('qualifications'),
  languages: collection<ProfileLanguage>('languages'),
  serviceAreas: collection<ServiceArea>('service-areas'),

  uploadQualificationDocument: (id: Id, file: File) =>
    apiClient.post<Qualification>(`${ME}/qualifications/${id}/document/`, form({ file })).then((r) => r.data),
  removeQualificationDocument: (id: Id) =>
    apiClient.delete<Qualification>(`${ME}/qualifications/${id}/document/`).then((r) => r.data),
  downloadQualificationDocument: (id: Id) =>
    apiClient.get<Blob>(`/profiles/qualifications/${id}/document/`, { responseType: 'blob' }).then((r) => r.data),

  portfolio: {
    list: () => apiClient.get<PortfolioItem[]>(`${ME}/portfolio/`).then((r) => r.data),
    create: (payload: object) => apiClient.post<PortfolioItem>(`${ME}/portfolio/`, payload).then((r) => r.data),
    update: (id: string, payload: object) =>
      apiClient.patch<PortfolioItem>(`${ME}/portfolio/${id}/`, payload).then((r) => r.data),
    remove: (id: string) => apiClient.delete(`${ME}/portfolio/${id}/`).then(() => undefined),
    reorder: (ids: string[]) => apiClient.post(`${ME}/portfolio/reorder/`, { ids }).then(() => undefined),
    uploadMedia: (id: string, file: File) =>
      apiClient.post<PortfolioMedia>(`${ME}/portfolio/${id}/media/`, form({ file })).then((r) => r.data),
    removeMedia: (id: string, mediaId: string) =>
      apiClient.delete(`${ME}/portfolio/${id}/media/${mediaId}/`).then(() => undefined),
    setCover: (id: string, mediaId: string) =>
      apiClient.post<PortfolioItem>(`${ME}/portfolio/${id}/media/${mediaId}/set-cover/`).then((r) => r.data),
  },

  publicProfile: (slug: string) => apiClient.get<PublicProfile>(`/profiles/${slug}/`).then((r) => r.data),
  report: (slug: string, payload: { reason: string; details: string }) =>
    apiClient.post(`/profiles/${slug}/report/`, payload).then((r) => r.data),
}

export const MY_PROFILE_KEY = ['professional', 'me'] as const

/** Mon profil ; `null` si je n'en ai pas encore (404 profile_not_found). */
export function useMyProfile(enabled = true) {
  return useQuery({
    queryKey: MY_PROFILE_KEY,
    enabled,
    queryFn: async () => {
      try {
        return await professionalApi.me()
      } catch (error) {
        if (error instanceof ApiError && error.status === 404) return null
        throw error
      }
    },
  })
}
