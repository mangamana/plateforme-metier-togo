/** Types des réponses de l'API d'authentification (backend apps/accounts). */

export type RoleCode =
  | 'CLIENT'
  | 'PROFESSIONAL'
  | 'TRAINER'
  | 'LEARNER'
  | 'TRAINING_CENTER'
  | 'RECRUITER'
  | 'VERIFICATION_AGENT'
  | 'MODERATOR'
  | 'ADMIN'

export type AssignmentPolicy = 'SELF_SERVICE' | 'REQUIRES_APPROVAL' | 'ADMIN_ONLY'

export type Role = {
  code: RoleCode
  name: string
  description: string
  assignment_policy: AssignmentPolicy
}

export type UserRole = {
  code: RoleCode
  name: string
  assignment_policy: AssignmentPolicy
  granted_at: string
}

export type CurrentUser = {
  id: string
  first_name: string
  last_name: string
  display_name: string
  phone_number: string
  email: string | null
  phone_verified: boolean
  email_verified: boolean
  roles: UserRole[]
  is_platform_admin: boolean
  /** Langue préférée (fr, ee, gej, kbp) ; le français sert de repli. */
  preferred_language?: string
  date_joined: string
}

export type OtpDispatch = {
  phone_number_masked: string
  expires_in: number
  resend_available_in: number
  /** « simulated » : aucun SMS réel n'a été envoyé (développement). */
  delivery: 'sms' | 'simulated'
  /** Présent uniquement en développement avec le fournisseur simulé. */
  dev_code?: string
}

export type SessionResponse = {
  access: string
  access_expires_in: number
  user: CurrentUser
}

export type RegisterResponse = SessionResponse & { otp: OtpDispatch | null }

export type PhoneStatus = {
  phone_verified: boolean
  phone_number_masked: string
  resend_available_in: number
  has_active_code: boolean
}

export type RoleRequestStatus = 'PENDING' | 'APPROVED' | 'REJECTED'

export type RoleRequest = {
  id: string
  user: { id: string; first_name: string; last_name: string; phone_number: string; phone_verified: boolean }
  requested_role: Role
  status: RoleRequestStatus
  reason: string
  review_note: string
  auto_approved: boolean
  reviewed_at: string | null
  created_at: string
}

export type Paginated<T> = { count: number; next: string | null; previous: string | null; results: T[] }
