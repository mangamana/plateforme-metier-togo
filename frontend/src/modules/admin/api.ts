/** API d'administration (/api/v1/admin/…). Les droits sont contrôlés par le serveur à chaque appel. */
import { apiClient } from '../../services/api'
import { cleanParams, type Params } from '../services/api'
import type {
  AdminContent,
  AdminOrganization,
  AdminPlan,
  AdminTransaction,
  AdminReport,
  AdminRole,
  AdminUser,
  AdminUserDetail,
  AuditEntry,
  CategoryRow,
  DashboardData,
  ModerationItem,
  Page,
  PlatformSettings,
  PublicSettings,
  VerificationItem,
} from '../../types/admin'

export type AdminKind = 'trainings' | 'jobs' | 'missions' | 'marketplace' | 'housing' | 'domestic' | 'posts'

const get = <R>(url: string, params?: Params) =>
  apiClient.get<R>(`/admin${url}`, { params: params ? cleanParams(params) : undefined }).then((r) => r.data)
const post = <R>(url: string, body: object = {}) => apiClient.post<R>(`/admin${url}`, body).then((r) => r.data)

export const adminApi = {
  dashboard: (params: Params) => get<DashboardData>('/dashboard/', params),

  users: (params: Params) => get<Page<AdminUser>>('/users/', params),
  user: (id: string) => get<AdminUserDetail>(`/users/${id}/`),
  updateUser: (id: string, payload: { first_name?: string; last_name?: string; display_name?: string }) =>
    apiClient.patch<AdminUserDetail>(`/admin/users/${id}/`, payload).then((r) => r.data),
  suspendUser: (id: string, reason: string) => post<AdminUserDetail>(`/users/${id}/suspend/`, { reason }),
  reactivateUser: (id: string, reason: string) => post<AdminUserDetail>(`/users/${id}/reactivate/`, { reason }),

  roles: () => get<AdminRole[]>('/roles/'),
  roleUsers: (code: string, params: Params = {}) => get<Page<AdminUser>>(`/roles/${code}/users/`, params),
  assignRole: (userId: string, role: string, note: string, password: string) =>
    post<AdminUserDetail>(`/users/${userId}/roles/`, { role, note, password }),
  revokeRole: (userId: string, role: string, note: string, password: string) =>
    post<AdminUserDetail>(`/users/${userId}/roles/revoke/`, { role, note, password }),

  verifications: (params: Params) => get<Page<VerificationItem>>('/verifications/', params),
  verification: (id: string) => get<VerificationItem>(`/verifications/${id}/`),
  verificationAction: (id: string, action: string, note = '') => post<VerificationItem>(`/verifications/${id}/${action}/`, { note }),

  organizations: (params: Params) => get<Page<AdminOrganization>>('/organizations/', params),
  setOrganizationStatus: (id: string, status: string, note: string) =>
    post<AdminOrganization>(`/organizations/${id}/verification/`, { status, note }),

  moderation: (params: Params) => get<Page<ModerationItem>>('/moderation/', params),
  moderate: (type: string, id: string, action: string, reason = '') => post<{ status: string }>(`/moderation/${type}/${id}/${action}/`, { reason }),
  moderationHistory: (type: string, id: string) => get<AuditEntry[]>(`/moderation/${type}/${id}/history/`),

  reports: (params: Params) => get<Page<AdminReport>>('/reports/', params),
  handleReport: (source: string, id: string, payload: { status: string; decision: string; internal_comment: string; assign_to_me: boolean }) =>
    post<AdminReport>(`/reports/${source}/${id}/handle/`, payload),

  auditLogs: (params: Params) => get<Page<AuditEntry>>('/audit-logs/', params),

  categories: (model: string, params: Params = {}) => get<Page<CategoryRow>>(`/categories/${model}/`, params),
  createCategory: (model: string, payload: object) => post<CategoryRow>(`/categories/${model}/`, payload),
  updateCategory: (model: string, id: number, payload: object) =>
    apiClient.patch<CategoryRow>(`/admin/categories/${model}/${id}/`, payload).then((r) => r.data),

  settings: () => get<PlatformSettings>('/settings/'),
  saveSettings: (payload: Partial<PlatformSettings> & { password?: string }) =>
    apiClient.put<PlatformSettings>('/admin/settings/', payload).then((r) => r.data),

  content: (kind: AdminKind, params: Params) => get<Page<AdminContent>>(`/${kind}/`, params),
  contentAction: (kind: AdminKind, id: string, action: string, reason = '') =>
    post<AdminContent>(`/${kind}/${id}/${action}/`, { reason }),

  plans: (params: Params) => get<Page<AdminPlan>>('/plans/', params),
  createPlan: (payload: object) => post<AdminPlan>('/plans/', payload),
  updatePlan: (id: number, payload: object) => apiClient.patch<AdminPlan>(`/admin/plans/${id}/`, payload).then((r) => r.data),
  transactions: (params: Params) => get<Page<AdminTransaction>>('/transactions/', params),

  /** Exports CSV : téléchargés avec la session (jamais d'URL publique). */
  exportCsv: (name: string, params: Params) =>
    apiClient.get<Blob>(`/admin/exports/${name}/`, { params: cleanParams(params), responseType: 'blob' }).then((r) => r.data),
}

export const publicSettingsApi = {
  get: () => apiClient.get<PublicSettings>('/public-settings/').then((r) => r.data),
}

/** Vérifications de l'utilisateur connecté (/api/v1/verifications/…). */
export const myVerificationsApi = {
  list: () => apiClient.get<VerificationItem[]>('/verifications/').then((r) => r.data),
  create: (kind: string, message: string) =>
    apiClient.post<VerificationItem>('/verifications/', { kind, message }).then((r) => r.data),
  upload: (id: string, file: File) => {
    const form = new FormData()
    form.append('file', file)
    return apiClient.post(`/verifications/${id}/documents/`, form).then((r) => r.data)
  },
  respond: (id: string, message: string) =>
    apiClient.post<VerificationItem>(`/verifications/${id}/respond/`, { message }).then((r) => r.data),
}
