/** Types des réponses de l'API Formation (backend apps/training). */
import type { Page, Reputation } from './services'

export type TrainingStatus =
  | 'DRAFT'
  | 'PENDING_REVIEW'
  | 'PUBLISHED'
  | 'FULL'
  | 'IN_PROGRESS'
  | 'COMPLETED'
  | 'CANCELLED'
  | 'ARCHIVED'
export type TrainingLevel = 'BEGINNER' | 'INTERMEDIATE' | 'ADVANCED'
export type TrainingType = 'CLASSROOM' | 'WORKSHOP' | 'APPRENTICESHIP' | 'INDIVIDUAL' | 'GROUP' | 'INTERNSHIP'
export type TrainingModality = 'IN_PERSON' | 'ONLINE' | 'HYBRID'
export type ApplicationStatus = 'PENDING' | 'UNDER_REVIEW' | 'ACCEPTED' | 'REJECTED' | 'WAITLISTED' | 'CANCELLED'

export type Provider = {
  kind: 'trainer' | 'center'
  name: string
  slug?: string
  id?: string
  logo: string | null
  verified: boolean
}

export type TrainingCard = {
  id: string
  slug: string
  title: string
  category: { id: number; name: string }
  profession: { id: number; name: string } | null
  provider: Provider
  level: TrainingLevel
  level_label: string
  training_type: TrainingType
  training_type_label: string
  modality: TrainingModality
  modality_label: string
  price: number
  is_free: boolean
  duration_hours: number | null
  duration_label: string
  start_date: string | null
  end_date: string | null
  registration_deadline: string | null
  capacity: number
  seats_left: number
  status: TrainingStatus
  status_label: string
  location_label: string
  cover_image: string | null
  skills: string[]
  published_at: string | null
}

export type TrainingDetail = TrainingCard & {
  description: string
  objectives: string
  prerequisites: string
  program: string
  conditions: string
  address: string
  images: string[]
  trainer: {
    id: string
    name: string
    presentation: string
    teaching_years: number | null
    professional_slug: string | null
    reputation: Reputation | null
  }
  center: { slug: string; name: string; description: string } | null
  my_application: { id: string; status: ApplicationStatus } | null
  apply_blocked_reason: string | null
  skills_detail: { id: number; name: string }[]
}

export type ManagedTraining = TrainingDetail & {
  accepted_total: number
  pending_total: number
  allowed_actions: string[]
  publication_errors: Record<string, string[]>
  can_edit: boolean
  trainer_id: string
  status_note: string
  skill_ids: number[]
  location: number | null
  locality_details: string
  open_reports: number
  created_at: string
  updated_at: string
}

export type TrainingProgress = { completed: number; total: number; percentage: number | null }

export type AcquiredSkill = {
  id: number
  skill: number
  skill_name: string
  training: string
  training_title: string
  provider_name: string
  level: '' | 'BEGINNER' | 'INTERMEDIATE' | 'ADVANCED'
  level_label: string
  acquired_at: string
  is_public: boolean
}

export type Application = {
  id: string
  training: {
    id: string
    title: string
    slug: string
    status: TrainingStatus
    status_label: string
    provider_name: string
    start_date: string | null
    end_date: string | null
    modality: TrainingModality
    duration_hours: number | null
  }
  status: ApplicationStatus
  status_label: string
  motivation: string
  experience: string
  availability_note: string
  decision_note: string
  trainer_remarks: string
  decided_at: string | null
  completed_at: string | null
  progress: TrainingProgress | null
  certificate_id: string | null
  acquired_skills: AcquiredSkill[]
  waitlist_position: number | null
  allowed_actions: string[]
  created_at: string
  updated_at: string
}

export type ManagerApplication = Application & {
  learner: { id: string; name: string; phone_number: string | null }
  attendance: { present: number; late: number; absent: number; excused: number; sessions: number }
}

export type TrainingModule = {
  id: string
  title: string
  description: string
  objectives: string
  position: number
  estimated_minutes: number | null
  resources: string
  status: 'DRAFT' | 'AVAILABLE'
  status_label: string
  completed: boolean | null
}

export type TrainingSession = { id: string; date: string; start_time: string | null; end_time: string | null; title: string }

export type Certificate = {
  id: string
  code: string
  issued_at: string
  training_title: string
  provider_name: string
  learner_name: string
  snapshot: { duration_hours: number | null; skills: { name: string; level: string }[]; start_date: string | null; end_date: string | null }
  is_valid: boolean
  revoked_at: string | null
  download_path: string
}

export type CertificateVerification = {
  valid: boolean
  code: string
  issued_at: string
  revoked_at: string | null
  learner_name: string
  training_title: string
  provider_name: string
  start_date: string | null
  end_date: string | null
  skills: { name: string; level: string }[]
  notice: string
}

export type Center = {
  id: string
  slug: string
  organization_name: string
  description: string
  logo: string | null
  cover_image: string | null
  phone_number: string
  email: string
  website: string
  address: string
  location_label: string
  open_trainings: number
  verified: boolean
  trainers: { id: string; name: string }[]
}

export type CenterMember = {
  id: string
  name: string
  status: 'INVITED' | 'ACTIVE' | 'DECLINED' | 'REMOVED'
  status_label: string
  organization_name: string
  created_at: string
}

export type TrainingStats = {
  published_trainings: number
  total_trainings: number
  applications: number
  pending_applications: number
  accepted_learners: number
  completed_trainings: number
  in_progress_trainings: number
  trainers?: number
}

export type TrainerPublic = {
  id: string
  name: string
  presentation: string
  teaching_years: number | null
  teaching_experience: string
  domains: string[]
  formats: string[]
  professional_slug: string | null
  reputation: Reputation | null
  trainings: TrainingCard[]
}

export type TrainingCategory = { id: number; name: string; slug: string; icon: string; open_trainings: number }
export type { Page }
