/** Appels à l'API /auth/ : un seul endroit pour toutes les URL d'authentification. */
import { apiClient } from '../../services/api'
import { sessionHttp } from '../../services/session'
import type {
  CurrentUser,
  OtpDispatch,
  Paginated,
  PhoneStatus,
  RegisterResponse,
  Role,
  RoleRequest,
  RoleRequestStatus,
  SessionResponse,
  UserRole,
} from '../../types/auth'

// Les erreurs de connexion (401 « identifiants incorrects ») ne doivent pas déclencher de renouvellement.
const noRefresh = { skipAuthRefresh: true }

export type RegisterPayload = {
  first_name: string
  last_name: string
  phone_number: string
  email: string | null
  password: string
  password_confirmation: string
  accept_terms: boolean
}

export const authApi = {
  register: (payload: RegisterPayload) =>
    apiClient.post<RegisterResponse>('/auth/register/', payload, noRefresh).then((r) => r.data),

  login: (phone_number: string, password: string) =>
    apiClient.post<SessionResponse>('/auth/login/', { phone_number, password }, noRefresh).then((r) => r.data),

  logout: () => sessionHttp.post('/auth/logout/').then(() => undefined),

  logoutAll: () => apiClient.post('/auth/logout-all/').then(() => undefined),

  me: () => apiClient.get<CurrentUser>('/auth/me/').then((r) => r.data),

  updateMe: (payload: Partial<Pick<CurrentUser, 'first_name' | 'last_name' | 'display_name' | 'email' | 'preferred_language'>>) =>
    apiClient.patch<CurrentUser>('/auth/me/', payload).then((r) => r.data),

  changePassword: (payload: { current_password: string; new_password: string; new_password_confirmation: string }) =>
    apiClient.post<SessionResponse>('/auth/change-password/', payload).then((r) => r.data),

  requestPasswordReset: (phone_number: string) =>
    apiClient
      .post<OtpDispatch & { detail: string }>('/auth/password-reset/request/', { phone_number }, noRefresh)
      .then((r) => r.data),

  confirmPasswordReset: (payload: {
    phone_number: string
    code: string
    new_password: string
    new_password_confirmation: string
  }) => apiClient.post<{ detail: string }>('/auth/password-reset/confirm/', payload, noRefresh).then((r) => r.data),

  phoneStatus: () => apiClient.get<PhoneStatus>('/auth/phone/status/').then((r) => r.data),
  sendOtp: () => apiClient.post<OtpDispatch>('/auth/phone/send-otp/').then((r) => r.data),
  resendOtp: () => apiClient.post<OtpDispatch>('/auth/phone/resend-otp/').then((r) => r.data),
  verifyOtp: (code: string) => apiClient.post<CurrentUser>('/auth/phone/verify-otp/', { code }).then((r) => r.data),

  roles: () => apiClient.get<Role[]>('/auth/roles/').then((r) => r.data),
  myRoles: () => apiClient.get<UserRole[]>('/auth/my-roles/').then((r) => r.data),
  deactivateRole: (code: string) => apiClient.post(`/auth/my-roles/${code}/deactivate/`).then(() => undefined),

  myRoleRequests: () => apiClient.get<Paginated<RoleRequest>>('/auth/role-requests/').then((r) => r.data),
  createRoleRequest: (role: string, reason = '') =>
    apiClient.post<RoleRequest>('/auth/role-requests/', { role, reason }).then((r) => r.data),

  allRoleRequests: (status: RoleRequestStatus = 'PENDING') =>
    apiClient
      .get<Paginated<RoleRequest>>('/auth/role-requests/', { params: { scope: 'all', status } })
      .then((r) => r.data),
  approveRoleRequest: (id: string, review_note = '') =>
    apiClient.post<RoleRequest>(`/auth/role-requests/${id}/approve/`, { review_note }).then((r) => r.data),
  rejectRoleRequest: (id: string, review_note: string) =>
    apiClient.post<RoleRequest>(`/auth/role-requests/${id}/reject/`, { review_note }).then((r) => r.data),
}
