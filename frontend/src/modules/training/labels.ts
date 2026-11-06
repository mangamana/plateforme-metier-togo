import type { ApplicationStatus, TrainingLevel, TrainingModality, TrainingStatus, TrainingType } from '../../types/training'

type Tone = 'neutral' | 'primary' | 'accent' | 'success' | 'danger' | 'warning'

export const TRAINING_STATUS: Record<TrainingStatus, { label: string; tone: Tone }> = {
  DRAFT: { label: 'Brouillon', tone: 'neutral' },
  PENDING_REVIEW: { label: 'En attente de validation', tone: 'warning' },
  PUBLISHED: { label: 'Publiée', tone: 'primary' },
  FULL: { label: 'Complète', tone: 'warning' },
  IN_PROGRESS: { label: 'En cours', tone: 'accent' },
  COMPLETED: { label: 'Terminée', tone: 'success' },
  CANCELLED: { label: 'Annulée', tone: 'danger' },
  ARCHIVED: { label: 'Archivée', tone: 'neutral' },
}

export const APPLICATION_STATUS: Record<ApplicationStatus, { label: string; tone: Tone }> = {
  PENDING: { label: 'En attente', tone: 'warning' },
  UNDER_REVIEW: { label: "En cours d'examen", tone: 'primary' },
  ACCEPTED: { label: 'Acceptée', tone: 'success' },
  REJECTED: { label: 'Refusée', tone: 'danger' },
  WAITLISTED: { label: "Liste d'attente", tone: 'accent' },
  CANCELLED: { label: 'Annulée', tone: 'neutral' },
}

export const LEVELS: { value: TrainingLevel; label: string }[] = [
  { value: 'BEGINNER', label: 'Débutant' },
  { value: 'INTERMEDIATE', label: 'Intermédiaire' },
  { value: 'ADVANCED', label: 'Avancé' },
]

export const TRAINING_TYPES: { value: TrainingType; label: string }[] = [
  { value: 'CLASSROOM', label: 'Formation en salle' },
  { value: 'WORKSHOP', label: 'Formation pratique en atelier' },
  { value: 'APPRENTICESHIP', label: "Apprentissage auprès d'un artisan" },
  { value: 'INDIVIDUAL', label: 'Formation individuelle' },
  { value: 'GROUP', label: 'Formation en groupe' },
  { value: 'INTERNSHIP', label: 'Stage pratique' },
]

export const MODALITIES: { value: TrainingModality; label: string }[] = [
  { value: 'IN_PERSON', label: 'Présentiel' },
  { value: 'ONLINE', label: 'En ligne' },
  { value: 'HYBRID', label: 'Hybride' },
]

export const ATTENDANCE = [
  { value: 'PRESENT', label: 'Présent' },
  { value: 'LATE', label: 'En retard' },
  { value: 'ABSENT', label: 'Absent' },
  { value: 'EXCUSED', label: 'Absence excusée' },
] as const

export const SORTS = [
  { value: 'relevance', label: 'Pertinence' },
  { value: 'start', label: 'Début le plus proche' },
  { value: 'recent', label: 'Plus récentes' },
  { value: 'price_asc', label: 'Prix croissant' },
  { value: 'price_desc', label: 'Prix décroissant' },
]

export const CERTIFICATE_NOTICE =
  "Une attestation Artimets est un document de suivi : ce n'est ni un diplôme, ni une certification reconnue par l'État."

export const priceLabel = (price: number, free: boolean): string =>
  free ? 'Gratuit' : `${new Intl.NumberFormat('fr-FR').format(price)} FCFA`
