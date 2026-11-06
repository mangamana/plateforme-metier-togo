import { formatPriceRange } from '../../utils/format'
import type { ProposalStatus, RequestStatus, Urgency } from '../../types/services'

type Tone = 'neutral' | 'primary' | 'accent' | 'success' | 'danger' | 'warning'

export const REQUEST_STATUS: Record<RequestStatus, { label: string; tone: Tone }> = {
  DRAFT: { label: 'Brouillon', tone: 'neutral' },
  PUBLISHED: { label: 'Publiée', tone: 'primary' },
  PROVIDER_SELECTED: { label: 'Prestataire sélectionné', tone: 'accent' },
  IN_PROGRESS: { label: 'En cours', tone: 'accent' },
  COMPLETED: { label: 'Terminée', tone: 'success' },
  CANCELLED: { label: 'Annulée', tone: 'danger' },
  EXPIRED: { label: 'Expirée', tone: 'warning' },
}

export const PROPOSAL_STATUS: Record<ProposalStatus, { label: string; tone: Tone }> = {
  PENDING: { label: 'En attente', tone: 'primary' },
  ACCEPTED: { label: 'Acceptée', tone: 'success' },
  REJECTED: { label: 'Refusée', tone: 'danger' },
  WITHDRAWN: { label: 'Retirée', tone: 'neutral' },
  EXPIRED: { label: 'Expirée', tone: 'warning' },
}

export const URGENCY: Record<Urgency, { label: string; tone: Tone }> = {
  LOW: { label: 'Pas pressé', tone: 'neutral' },
  NORMAL: { label: 'Normale', tone: 'neutral' },
  HIGH: { label: 'Rapide', tone: 'warning' },
  URGENT: { label: 'Urgent', tone: 'danger' },
}

export const URGENCY_OPTIONS = (Object.keys(URGENCY) as Urgency[]).map((value) => ({
  value,
  label: URGENCY[value].label,
}))

export const REQUEST_STATUS_FILTERS: { value: string; label: string }[] = [
  { value: '', label: 'Toutes' },
  ...(Object.keys(REQUEST_STATUS) as RequestStatus[]).map((value) => ({ value, label: REQUEST_STATUS[value].label })),
]

export const REVIEW_CRITERIA = [
  { key: 'rating_quality', label: 'Qualité du travail' },
  { key: 'rating_timeliness', label: 'Respect des délais' },
  { key: 'rating_communication', label: 'Communication' },
  { key: 'rating_professionalism', label: 'Professionnalisme' },
] as const

export const REPORT_REASONS = [
  { value: 'HARASSMENT', label: 'Harcèlement ou insultes' },
  { value: 'FRAUD', label: "Tentative d'arnaque" },
  { value: 'SPAM', label: 'Messages indésirables' },
  { value: 'INAPPROPRIATE', label: 'Contenu inapproprié' },
  { value: 'OTHER', label: 'Autre' },
]

export function budgetLabel(request: { budget_min: number | null; budget_max: number | null }): string {
  return formatPriceRange(request.budget_min, request.budget_max) || 'Budget non précisé'
}

export function formatDateTime(iso: string | null | undefined): string {
  return iso
    ? new Date(iso).toLocaleString('fr-FR', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' })
    : ''
}

/** « il y a 5 min », « hier 14:05 », sinon la date. */
export function formatRelative(iso: string | null | undefined, now = Date.now()): string {
  if (!iso) return ''
  const then = new Date(iso).getTime()
  const minutes = Math.round((now - then) / 60_000)
  if (minutes < 1) return "à l'instant"
  if (minutes < 60) return `il y a ${minutes} min`
  const hours = Math.round(minutes / 60)
  if (hours < 24) return `il y a ${hours} h`
  return formatDateTime(iso)
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} o`
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} Ko`
  return `${(bytes / 1024 / 1024).toFixed(1)} Mo`
}
