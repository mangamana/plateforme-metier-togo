/** Types des réponses de l'API de la phase 4 (demandes, propositions, messagerie, notifications, avis). */

export type Page<T> = { count: number; next: string | null; previous: string | null; results: T[] }

export type RequestStatus =
  | 'DRAFT'
  | 'PUBLISHED'
  | 'PROVIDER_SELECTED'
  | 'IN_PROGRESS'
  | 'COMPLETED'
  | 'CANCELLED'
  | 'EXPIRED'
export type Urgency = 'LOW' | 'NORMAL' | 'HIGH' | 'URGENT'
export type ProposalStatus = 'PENDING' | 'ACCEPTED' | 'REJECTED' | 'WITHDRAWN' | 'EXPIRED'

export type Reputation = {
  average: number | null
  count: number
  completed_jobs: number
  criteria: {
    quality: number | null
    timeliness: number | null
    communication: number | null
    professionalism: number | null
  }
}

export type RequestAttachment = {
  id: string
  kind: string
  original_name: string
  content_type: string
  size_bytes: number
  /** Chemin relatif à l'API : le téléchargement exige la session (pas d'URL publique). */
  download_path: string
}

type Named = { id: number; name: string }

type RequestBase = {
  id: string
  title: string
  description: string
  category: Named
  profession: Named | null
  specialty: Named | null
  location_label: string
  budget_min: number | null
  budget_max: number | null
  desired_date: string | null
  urgency: Urgency
  urgency_label: string
  status: RequestStatus
  status_label: string
  published_at: string | null
  expires_at: string | null
  attachments: RequestAttachment[]
  proposals_count: number
  allowed_actions: string[]
  created_at: string
}

export type ProviderSummary = {
  id: string
  slug: string
  name: string
  title: string
  photo: string | null
  reputation: Reputation
}

/** Vue du client propriétaire. */
export type ClientRequest = RequestBase & {
  location: number | null
  location_text: string
  address_details: string
  selected_at: string | null
  started_at: string | null
  completed_at: string | null
  cancelled_at: string | null
  cancel_reason: string
  agreed_amount: number | null
  provider: ProviderSummary | null
  conversations_count: number
  can_review: boolean
  review_id: string | null
  updated_at: string
}

/** Vue d'un professionnel : ni adresse précise (sauf prestataire retenu), ni téléphone. */
export type ProRequest = RequestBase & {
  client_name: string
  address_details: string
  is_selected_provider: boolean
  agreed_amount: number | null
  my_proposal: { id: string; status: ProposalStatus; amount: number } | null
}

export type RequestEvent = {
  id: number
  event: string
  event_label: string
  from_status: string
  to_status: string
  note: string
  actor_name: string
  created_at: string
}

export type ProfessionalSummary = {
  id: string
  slug: string
  name: string
  title: string
  profession: string
  photo: string | null
  location: string
  phone_verified: boolean
  portfolio_count: number
  years_of_experience: number | null
  reputation: Reputation
}

export type Proposal = {
  id: string
  request: { id: string; title: string; status: RequestStatus; client_id: string }
  professional: ProfessionalSummary
  description: string
  amount: number
  delay_days: number
  available_from: string | null
  conditions: string
  valid_until: string | null
  status: ProposalStatus
  status_label: string
  has_attachment: boolean
  attachment_name: string
  decision_note: string
  decided_at: string | null
  allowed_actions: string[]
  conversation_id: string | null
  created_at: string
  updated_at: string
}

export type ConversationSummary = {
  id: string
  request: {
    kind?: 'service_request' | 'job_application' | 'listing'
    id: string
    title: string
    status: RequestStatus | string
    status_label?: string
    opportunity_id?: string
    is_mine: boolean
  }
  other: { id: string; name: string; slug: string | null; photo: string | null }
  last_message: { preview: string; created_at: string; is_mine: boolean } | null
  last_message_at: string | null
  unread_count: number
  blocked_by_me: boolean
  can_send?: boolean
  created_at: string
}

export type MessageAttachment = {
  id: string
  kind: string
  original_name: string
  content_type: string
  size_bytes: number
  download_path: string
}

export type ChatMessage = {
  id: string
  kind: 'TEXT' | 'AUDIO'
  body: string
  is_mine: boolean
  is_read: boolean
  attachments: MessageAttachment[]
  created_at: string
}

export type NotificationType =
  | 'REQUEST_MATCH'
  | 'PROPOSAL_RECEIVED'
  | 'PROPOSAL_ACCEPTED'
  | 'PROPOSAL_REJECTED'
  | 'MESSAGE_RECEIVED'
  | 'REVIEW_RECEIVED'
  | 'REQUEST_STATUS'
  | 'REMINDER'

export type AppNotification = {
  id: number
  type: NotificationType
  type_label: string
  title: string
  body: string
  target_url: string
  is_read: boolean
  read_at: string | null
  created_at: string
  updated_at: string
}

export type NotificationPreference = {
  type: NotificationType
  label: string
  in_app: boolean
  sms: boolean
  email: boolean
}

export type NotificationPreferences = {
  channels_available: { in_app: boolean; sms: boolean; email: boolean }
  preferences: NotificationPreference[]
}

export type Review = {
  id: string
  request: string
  request_title: string
  author_name: string
  professional_name: string
  professional_slug: string
  rating_overall: number
  rating_quality: number
  rating_timeliness: number
  rating_communication: number
  rating_professionalism: number
  comment: string
  reply: string
  replied_at: string | null
  is_mine: boolean
  status: 'PUBLISHED' | 'HIDDEN'
  created_at: string
}

export type ReviewsPage = Page<Review> & { summary: Reputation }
