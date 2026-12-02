/** Types des API de la phase 3 (profils, référentiels, portfolio, organisations). */

export type Id = number

export type Category = { id: Id; name: string; slug: string; description: string; icon: string; profession_count: number }
export type Profession = {
  id: Id
  name: string
  slug: string
  description: string
  synonyms: string[]
  category: { id: Id; name: string; slug: string }
}
export type Specialty = { id: Id; name: string; slug: string }
export type Skill = { id: Id; name: string; status: 'VALIDATED' | 'PENDING' }
export type Language = { id: Id; name: string; code: string }

export type LocationType = 'COUNTRY' | 'REGION' | 'PREFECTURE' | 'COMMUNE' | 'CANTON' | 'DISTRICT' | 'QUARTER' | 'VILLAGE'
export type Location = {
  id: Id
  name: string
  location_type: LocationType
  location_type_label: string
  parent_id: Id | null
  country_code: string
  path_label: string
}
export type LocationSummary = { id: Id; name: string; location_type: LocationType } | null

export type Visibility = 'DRAFT' | 'PUBLISHED' | 'SUSPENDED' | 'ARCHIVED'
export type AvailabilityStatus =
  | 'AVAILABLE'
  | 'BUSY'
  | 'UNAVAILABLE'
  | 'BY_APPOINTMENT'
  | 'FROM_DATE'
  | 'PART_TIME'
  | 'MISSIONS_ONLY'
export type PricingMode = 'HOURLY' | 'DAILY' | 'FIXED' | 'ON_QUOTE'
export type LocationPrecision = 'REGION' | 'PREFECTURE' | 'COMMUNE' | 'QUARTER'

export type CompletionCriterion = { key: string; label: string; weight: number; done: boolean }
export type Requirement = { key: string; label: string; done: boolean }

export type ProfessionalProfile = {
  id: string
  slug: string
  public_name: string
  professional_title: string
  short_description: string
  biography: string
  years_of_experience: number | null
  profile_photo_url: string | null
  profile_photo_thumbnail_url: string | null
  cover_photo_url: string | null
  main_profession: Profession | null
  other_professions: { id: Id; name: string }[]
  specialties: { id: Id; name: string; profession_id: Id }[]
  phone_number_public: string
  whatsapp_number: string
  email_public: string
  website: string
  region: LocationSummary
  prefecture: LocationSummary
  commune: LocationSummary
  quarter: LocationSummary
  locality_details: string
  address_details: string
  latitude: string | null
  longitude: string | null
  public_location_precision: LocationPrecision
  public_location: string
  can_travel: boolean
  accepts_remote_work: boolean
  availability_status: AvailabilityStatus
  is_available: boolean
  availability_message: string
  availability_updated_at: string | null
  pricing_mode: PricingMode
  indicative_min_price: number | null
  indicative_max_price: number | null
  currency: 'XOF'
  profile_completion_percentage: number
  completion: { percentage: number; criteria: CompletionCriterion[] }
  visibility_status: Visibility
  publication: {
    status: Visibility
    status_label: string
    published_at: string | null
    suspension_reason: string
    requirements: Requirement[]
  }
  counts: {
    skills: number
    experiences: number
    qualifications: number
    languages: number
    service_areas: number
    portfolio_total: number
    portfolio_public: number
  }
  created_at: string
  updated_at: string
}

export type SkillLevel = 'BEGINNER' | 'INTERMEDIATE' | 'ADVANCED' | 'EXPERT'
export type ProfessionalSkill = {
  id: Id
  skill: { id: Id; name: string; status: Skill['status'] }
  level: SkillLevel
  level_label: string
  years_of_practice: number | null
  description: string
  is_primary: boolean
}

export type Experience = {
  id: Id
  position: string
  organization: string
  description: string
  start_date: string
  end_date: string | null
  is_current: boolean
  location: Id | null
  location_text: string
  location_label: string
}

export type QualificationStatus = 'DECLARED' | 'PENDING' | 'VERIFIED' | 'REJECTED'
export type Qualification = {
  id: Id
  title: string
  issuing_organization: string
  description: string
  issue_date: string | null
  expiry_date: string | null
  verification_status: QualificationStatus
  verification_status_label: string
  has_document: boolean
  document_name: string
}

export type LanguageLevel = 'BASIC' | 'INTERMEDIATE' | 'FLUENT' | 'NATIVE'
export type ProfileLanguage = { id: Id; language: Language; level: LanguageLevel; level_label: string }

export type ServiceArea = {
  id: Id
  location: Id
  location_label: string
  location_type: LocationType
  radius_km: number | null
  notes: string
}

export type PortfolioMedia = {
  id: string
  media_type: 'IMAGE' | 'VIDEO'
  url: string
  thumbnail_url: string | null
  width: number | null
  height: number | null
  size_bytes: number
  caption: string
  sort_order: number
}

export type PortfolioItem = {
  id: string
  title: string
  description: string
  profession: { id: Id; name: string } | null
  category: { id: Id; name: string } | null
  completion_date: string | null
  location_label: string
  is_featured: boolean
  visibility_status: 'PUBLIC' | 'PRIVATE'
  sort_order: number
  cover_id: string | null
  media: PortfolioMedia[]
  created_at: string
  updated_at: string
}

export type PublicProfile = {
  slug: string
  public_name: string
  professional_title: string
  short_description: string
  biography: string
  years_of_experience: number | null
  profile_photo_url: string | null
  cover_photo_url: string | null
  main_profession: Profession | null
  other_professions: string[]
  specialties: string[]
  skills: {
    name: string
    level: SkillLevel
    level_label: string
    years_of_practice: number | null
    description: string
    is_primary: boolean
  }[]
  experiences: {
    position: string
    organization: string
    description: string
    start_date: string
    end_date: string | null
    is_current: boolean
    location: string
  }[]
  qualifications: {
    title: string
    issuing_organization: string
    issue_date: string | null
    expiry_date: string | null
    verification_status: QualificationStatus
    verification_status_label: string
  }[]
  languages: { name: string; level_label: string }[]
  location: { label: string; precision: LocationPrecision }
  service_areas: { label: string; radius_km: number | null; notes: string }[]
  availability: {
    status: AvailabilityStatus
    label: string
    message: string
    can_travel: boolean
    accepts_remote_work: boolean
  }
  pricing: { mode: PricingMode; mode_label: string; min: number | null; max: number | null; currency: string; is_indicative: boolean }
  contacts: { phone: string; email: string; website: string }
  verifications: { phone_verified: boolean; verified_qualifications: number }
  portfolio: PortfolioItem[]
  updated_at: string
}

export type OrganizationType = 'TRAINING_CENTER' | 'COMPANY' | 'WORKSHOP' | 'ASSOCIATION' | 'COOPERATIVE' | 'OTHER'
export type Organization = {
  id: string
  slug: string
  organization_name: string
  organization_type: OrganizationType
  organization_type_label: string
  description: string
  logo_url: string | null
  cover_image_url: string | null
  phone_number: string
  email: string
  website: string
  address: string
  location: Id | null
  location_label: string
  locality_details: string
  registration_number: string
  verification_status: 'UNVERIFIED' | 'PENDING' | 'VERIFIED' | 'REJECTED'
  verification_status_label: string
  created_at: string
  updated_at: string
}

export type TrainingFormat = 'IN_PERSON' | 'ONLINE' | 'HYBRID'
export type TrainerProfile = {
  id: Id
  presentation: string
  domains_of_training: Id[]
  teaching_experience: string
  teaching_years: number | null
  training_formats: TrainingFormat[]
  availability: string
  languages: Id[]
  indicative_price: number | null
  currency: 'XOF'
  has_professional_profile: boolean
  domains_detail: { id: Id; name: string }[]
  created_at: string
  updated_at: string
}
