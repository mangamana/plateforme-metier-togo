/** Types des réponses de l'API Logements et Aide à domicile (backend apps/housing, apps/domestic). */
import type { Page } from './services'

export type { Page }

export type PropertyOffer = 'RENT' | 'SALE'
export type PropertyStatus = 'DRAFT' | 'PUBLISHED' | 'SUSPENDED' | 'CLOSED'
export type VisitStatus = 'PENDING' | 'ACCEPTED' | 'DECLINED' | 'CANCELLED'

export type PropertyPhoto = { id: string; url: string | null; thumbnail_url: string | null; position: number }

export type Property = {
  id: string
  offer: PropertyOffer
  offer_label: string
  property_type: string
  type_label: string
  title: string
  description: string
  price: number
  deposit_months: number
  bedrooms: number
  bathrooms: number
  surface_m2: number | null
  furnished: boolean
  has_water: boolean
  has_electricity: boolean
  location: number | null
  location_label: string
  neighborhood: string
  address_details: string
  available_from: string | null
  photos: PropertyPhoto[]
  cover_url: string | null
  status: PropertyStatus
  status_label: string
  status_note: string
  owner: { id: string; name: string }
  is_mine: boolean
  published_at: string | null
  created_at: string
}

export type Visit = {
  id: string
  property: string
  property_title: string
  property_owner: string
  visitor_name: string
  scheduled_at: string
  message: string
  status: VisitStatus
  status_label: string
  owner_note: string
  address_details: string
  decided_at: string | null
  created_at: string
}

export type DomesticOffer = {
  id: string
  provider_type: 'PERSON' | 'AGENCY'
  provider_label: string
  display_name: string
  services: string[]
  service_labels: string[]
  description: string
  experience_years: number
  availability: string
  availability_label: string
  expected_pay: number | null
  pay_period: string
  pay_label: string
  location: number | null
  location_label: string
  neighborhood: string
  languages: string
  has_whatsapp: boolean
  contact_phone: string
  phone_hint: string
  phone_visible: boolean
  status: 'DRAFT' | 'PUBLISHED' | 'PAUSED' | 'SUSPENDED'
  status_label: string
  status_note: string
  is_mine: boolean
  created_at: string
}
