/** Types des réponses de l'API Marketplace, Assistant et Abonnements (backend apps/marketplace, assistant, billing). */
import type { Page } from './services'

export type { Page }

export type ListingKind = 'SALE' | 'RENTAL'
export type ListingStatus = 'DRAFT' | 'PUBLISHED' | 'SUSPENDED' | 'CLOSED'
export type ReservationStatus = 'PENDING' | 'ACCEPTED' | 'DECLINED' | 'CANCELLED'

export type Listing = {
  id: string
  kind: ListingKind
  kind_label: string
  title: string
  description: string
  category: number
  category_name: string
  price: number
  rental_period: '' | 'DAY' | 'WEEK' | 'MONTH'
  period_label: string
  condition: string
  condition_label: string
  location: number | null
  location_label: string
  locality_details: string
  cover_url: string | null
  status: ListingStatus
  status_label: string
  status_note: string
  owner: { id: string; name: string }
  is_mine: boolean
  published_at: string | null
  created_at: string
}

export type Reservation = {
  id: string
  listing: string
  listing_title: string
  listing_owner: string
  renter_name: string
  start_date: string
  end_date: string
  message: string
  status: ReservationStatus
  status_label: string
  decided_at: string | null
  created_at: string
}

export type SearchCard = { type: string; id: string; title: string; subtitle: string; link: string }
export type SearchResults = {
  query: string
  interpreted: { mode: 'keywords'; keywords: string[]; sources: string[] }
  results: Record<'professionals' | 'jobs' | 'trainings' | 'listings', SearchCard[]>
  total: number
}
export type Recommendations = {
  personalized: boolean
  reasons: string[]
  jobs: SearchCard[]
  trainings: SearchCard[]
  listings: SearchCard[]
}
export type AiStatus = { assistant: boolean; transcription: boolean; provider: string; message: string }

export type Plan = {
  code: string
  name: string
  description: string
  feature_list: string[]
  price: number
  duration_days: number
  audience: string
}
export type Subscription = {
  id: string
  plan: Plan
  status: 'ACTIVE' | 'EXPIRED' | 'CANCELLED'
  status_label: string
  starts_at: string
  ends_at: string
  auto_renew: boolean
  is_test: boolean
}
export type Transaction = {
  id: string
  reference: string
  plan_name: string
  amount: number
  currency: string
  status: 'PENDING' | 'SUCCEEDED' | 'FAILED' | 'CANCELLED'
  status_label: string
  provider: string
  is_test: boolean
  failure_reason: string
  created_at: string
  settled_at: string | null
}
export type PaymentStatus = { provider: string; enabled: boolean; test_mode: boolean; message: string }
