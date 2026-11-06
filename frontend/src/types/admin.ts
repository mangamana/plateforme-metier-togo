/** Types des réponses de l'API d'administration (backend apps/administration). */
import type { Page } from './services'

export type Point = { date: string; count: number }

export type DashboardData = {
  period: { granularity: 'day' | 'week' | 'month' | 'year'; start: string; end: string }
  totals: Record<
    | 'users' | 'new_users' | 'professionals' | 'clients' | 'trainers' | 'training_centers' | 'companies'
    | 'trainings_published' | 'jobs_published' | 'missions_published' | 'service_requests' | 'applications'
    | 'reviews_published' | 'open_reports' | 'pending_verifications' | 'pending_moderation',
    number
  >
  charts: {
    registrations: Point[]
    trainings: Point[]
    opportunities: Point[]
    service_requests: Point[]
    applications: Point[]
    profiles_by_role: { role: string; label: string; count: number }[]
    professionals_by_region: { region: string; count: number }[]
  }
  activity: Record<'new_requests' | 'new_trainings' | 'new_opportunities' | 'new_applications' | 'new_reviews', number>
}

export type AdminUser = {
  id: string
  phone_number: string
  first_name: string
  last_name: string
  display_name: string
  email: string | null
  is_active: boolean
  is_superuser: boolean
  phone_verified: boolean
  date_joined: string
  roles: { code: string; name: string }[]
  open_reports?: number
}

export type AdminUserDetail = AdminUser & {
  email_verified: boolean
  activity: Record<string, number>
  verifications: { id: string; kind: string; kind_label: string; status: string; status_label: string }[]
  history: { id: number; action: string; actor: string; created_at: string; details: Record<string, unknown> }[]
}

export type AdminRole = { code: string; name: string; description: string; assignment_policy: string; members: number; privileged: boolean }

export type VerificationStatus = 'PENDING' | 'IN_REVIEW' | 'INFO_REQUESTED' | 'VALIDATED' | 'REJECTED' | 'SUSPENDED'

export type VerificationItem = {
  id: string
  kind: string
  kind_label: string
  status: VerificationStatus
  status_label: string
  applicant: { id: string; name: string; phone_number?: string }
  subject: string
  message: string
  requested_info: string
  decision_note: string
  documents: { id: string; label: string; original_name: string; content_type: string; size_bytes: number }[]
  events: { id: number; action: string; action_label: string; actor: string; note: string; created_at: string }[]
  allowed_actions: string[]
  created_at: string
  updated_at: string
}

export type AdminOrganization = {
  id: string
  slug: string
  organization_name: string
  organization_type: string
  type_label: string
  owner: { id: string; name: string }
  registration_number: string
  verification_status: string
  verification_label: string
  is_active: boolean
  created_at: string
  verifications: { id: string; status: string; status_label: string; created_at: string }[]
}

export type ModerationItem = {
  type: string
  type_label: string
  id: string
  title: string
  status: string
  reason: 'PENDING_REVIEW' | 'REPORTED'
  priority: 'URGENT' | 'HIGH' | 'NORMAL' | 'LOW'
  reports: number
  created_at: string
  actions: string[]
}

export type AdminReport = {
  source: string
  id: string
  target_type: string
  target_id: string
  target_label: string
  reporter: string
  category: string
  category_label: string
  description: string
  status: string
  priority: 'URGENT' | 'HIGH' | 'NORMAL' | 'LOW'
  assigned_to: string | null
  decision: string
  internal_comment: string
  created_at: string
}

export type AuditEntry = {
  id: number
  action: string
  actor: string | null
  target_type: string
  target_id: string
  target_label: string
  details: Record<string, unknown>
  ip_address: string | null
  created_at: string
}

export type CategoryRow = {
  id: number
  name: string
  is_active: boolean
  usage: number
  extra: string
  parent?: string
}

export type PlatformSettings = {
  platform_name: string
  contact_email: string
  contact_phone: string
  public_message: string
  maintenance_mode: boolean
  maintenance_message: string
  require_training_approval: boolean | null
  require_job_approval: boolean | null
  logo: string | null
  updated_at: string | null
}

export type PublicSettings = Pick<PlatformSettings, 'platform_name' | 'contact_email' | 'contact_phone' | 'public_message' | 'maintenance_mode' | 'maintenance_message' | 'logo'>

export type AdminContent = {
  id: string
  title: string
  owner: string
  status: string
  status_label: string
  created_at: string
  reports: number
  suspended_by_admin: boolean
  detail_path: string
}

export type AdminPlan = {
  id: number
  code: string
  name: string
  description: string
  features: string
  price: number
  duration_days: number
  audience: string
  display_order: number
  is_active: boolean
  subscribers: number
}

export type AdminTransaction = {
  id: string
  reference: string
  user: string
  plan: string
  amount: number
  currency: string
  status: 'PENDING' | 'SUCCEEDED' | 'FAILED' | 'CANCELLED'
  status_label: string
  provider: string
  is_test: boolean
  created_at: string
  settled_at: string | null
}

export type { Page }
