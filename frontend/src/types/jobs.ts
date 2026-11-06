/** Types des réponses de l'API Emploi et missions (backend apps/jobs). */
import type { Page, Reputation } from './services'

export type OpportunityKind = 'JOB' | 'MISSION'
export type OpportunityType =
  | 'PERMANENT'
  | 'FIXED_TERM'
  | 'INTERNSHIP'
  | 'APPRENTICESHIP'
  | 'TEMPORARY_MISSION'
  | 'DAILY_MISSION'
  | 'CASUAL'
  | 'ONE_OFF_SERVICE'
export type WorkMode = 'IN_PERSON' | 'REMOTE' | 'HYBRID' | 'ON_CLIENT_SITE'
export type Experience = 'NONE' | 'JUNIOR' | 'INTERMEDIATE' | 'SENIOR'
export type OpportunityStatus = 'DRAFT' | 'PENDING_REVIEW' | 'PUBLISHED' | 'SUSPENDED' | 'FILLED' | 'EXPIRED' | 'CANCELLED' | 'ARCHIVED'
export type JobApplicationStatus = 'SENT' | 'UNDER_REVIEW' | 'SHORTLISTED' | 'INTERVIEW_PROPOSED' | 'ACCEPTED' | 'REJECTED' | 'WITHDRAWN'
export type InterviewStatus = 'PROPOSED' | 'ACCEPTED' | 'DECLINED' | 'CHANGE_REQUESTED' | 'CANCELLED'
export type InterviewMode = 'IN_PERSON' | 'PHONE' | 'ONLINE'

export type OpportunityCard = {
  id: string
  slug: string
  kind: OpportunityKind
  opportunity_type: OpportunityType
  type_label: string
  title: string
  category: { id: number; name: string }
  profession: { id: number; name: string } | null
  poster: { kind: 'organization' | 'person'; name: string; slug: string | null; verified: boolean }
  work_mode: WorkMode
  work_mode_label: string
  experience: Experience
  experience_label: string
  positions: number
  compensation: { min: number | null; max: number | null; period: string; label: string }
  is_urgent: boolean
  start_date: string | null
  end_date: string | null
  application_deadline: string | null
  location_label: string
  status: OpportunityStatus
  status_label: string
  published_at: string | null
  skills: string[]
  notice: string
}

export type OpportunityDetail = OpportunityCard & {
  description: string
  qualifications: string
  conditions: string
  selection_process: string
  work_period: string
  estimated_duration: string
  start_time: string | null
  end_time: string | null
  my_application: { id: string; status: JobApplicationStatus } | null
  apply_blocked_reason: string | null
  skills_detail: { id: number; name: string }[]
  address_details: string
  poster_about: string
}

export type ManagedOpportunity = OpportunityDetail & {
  applications_total: number
  pending_total: number
  accepted_total: number
  allowed_actions: string[]
  publication_errors: Record<string, string[]>
  skill_ids: number[]
  location: number | null
  locality_details: string
  status_note: string
  suspended_by_admin: boolean
  created_at: string
  updated_at: string
}

export type Interview = {
  id: string
  application: string
  scheduled_at: string
  duration_minutes: number | null
  mode: InterviewMode
  mode_label: string
  location_or_link: string
  message: string
  candidate_message: string
  status: InterviewStatus
  status_label: string
  context: { application: string; opportunity_id: string; opportunity_title: string; candidate: string }
  allowed_actions: string[]
  created_at: string
}

export type JobApplication = {
  id: string
  opportunity: {
    id: string
    title: string
    kind: OpportunityKind
    type_label: string
    status: OpportunityStatus
    status_label: string
    poster_name: string
    start_date: string | null
    application_deadline: string | null
  }
  status: JobApplicationStatus
  status_label: string
  message: string
  has_cv: boolean
  cv_name: string
  decision_message: string
  decided_at: string | null
  interviews: Interview[]
  allowed_actions: string[]
  conversation_id: string | null
  created_at: string
  updated_at: string
}

export type RecruiterApplication = JobApplication & {
  recruiter_note: string
  applicant: {
    id: string
    name: string
    phone_number: string | null
    profile: { slug: string; title: string; location: string; availability: string; reputation: Reputation } | null
  }
}

export type RecruitmentStats = {
  published_offers: number
  total_offers: number
  applications: number
  pending_applications: number
  shortlisted: number
  accepted: number
  upcoming_interviews: number
  filled_offers: number
}

export type AvailabilityStatus =
  | 'AVAILABLE'
  | 'FROM_DATE'
  | 'PART_TIME'
  | 'MISSIONS_ONLY'
  | 'BUSY'
  | 'BY_APPOINTMENT'
  | 'UNAVAILABLE'

export type AvailableProfessional = {
  slug: string
  name: string
  title: string
  profession: string
  location: string
  availability: { status: AvailabilityStatus; label: string; available_from: string | null; message: string }
  reputation: Reputation
}

export type RecruiterPage = {
  recruiter: {
    slug: string
    organization_name: string
    type_label: string
    description: string
    logo: string | null
    website: string
    location_label: string
    verified: boolean
  }
  offers: OpportunityCard[]
}

export type { Page }
