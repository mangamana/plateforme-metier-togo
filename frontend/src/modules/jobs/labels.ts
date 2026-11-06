import type {
  AvailabilityStatus,
  Experience,
  InterviewMode,
  InterviewStatus,
  JobApplicationStatus,
  OpportunityStatus,
  OpportunityType,
  WorkMode,
} from '../../types/jobs'

type Tone = 'neutral' | 'primary' | 'accent' | 'success' | 'danger' | 'warning'

export const OFFER_STATUS: Record<OpportunityStatus, { label: string; tone: Tone }> = {
  DRAFT: { label: 'Brouillon', tone: 'neutral' },
  PENDING_REVIEW: { label: 'En attente de validation', tone: 'warning' },
  PUBLISHED: { label: 'Publiée', tone: 'primary' },
  SUSPENDED: { label: 'Suspendue', tone: 'warning' },
  FILLED: { label: 'Pourvue', tone: 'success' },
  EXPIRED: { label: 'Expirée', tone: 'neutral' },
  CANCELLED: { label: 'Annulée', tone: 'danger' },
  ARCHIVED: { label: 'Archivée', tone: 'neutral' },
}

export const APPLICATION_STATUS: Record<JobApplicationStatus, { label: string; tone: Tone }> = {
  SENT: { label: 'Envoyée', tone: 'primary' },
  UNDER_REVIEW: { label: "En cours d'examen", tone: 'primary' },
  SHORTLISTED: { label: 'Présélectionnée', tone: 'accent' },
  INTERVIEW_PROPOSED: { label: 'Entretien proposé', tone: 'accent' },
  ACCEPTED: { label: 'Acceptée', tone: 'success' },
  REJECTED: { label: 'Refusée', tone: 'danger' },
  WITHDRAWN: { label: 'Retirée', tone: 'neutral' },
}

export const INTERVIEW_STATUS: Record<InterviewStatus, { label: string; tone: Tone }> = {
  PROPOSED: { label: 'Proposé', tone: 'warning' },
  ACCEPTED: { label: 'Accepté', tone: 'success' },
  DECLINED: { label: 'Refusé', tone: 'danger' },
  CHANGE_REQUESTED: { label: 'Modification demandée', tone: 'accent' },
  CANCELLED: { label: 'Annulé', tone: 'neutral' },
}

export const JOB_TYPES: { value: OpportunityType; label: string }[] = [
  { value: 'PERMANENT', label: 'Emploi permanent' },
  { value: 'FIXED_TERM', label: 'Emploi à durée déterminée' },
  { value: 'INTERNSHIP', label: 'Stage' },
  { value: 'APPRENTICESHIP', label: 'Apprentissage' },
]

export const MISSION_TYPES: { value: OpportunityType; label: string }[] = [
  { value: 'TEMPORARY_MISSION', label: 'Mission temporaire' },
  { value: 'DAILY_MISSION', label: 'Mission à la journée' },
  { value: 'CASUAL', label: 'Travail occasionnel' },
  { value: 'ONE_OFF_SERVICE', label: 'Prestation professionnelle ponctuelle' },
]

export const WORK_MODES: { value: WorkMode; label: string }[] = [
  { value: 'IN_PERSON', label: 'Présentiel' },
  { value: 'REMOTE', label: 'À distance' },
  { value: 'HYBRID', label: 'Hybride' },
  { value: 'ON_CLIENT_SITE', label: 'Sur site du client' },
]

export const EXPERIENCES: { value: Experience; label: string }[] = [
  { value: 'NONE', label: 'Aucune expérience requise' },
  { value: 'JUNIOR', label: 'Moins de 2 ans' },
  { value: 'INTERMEDIATE', label: '2 à 5 ans' },
  { value: 'SENIOR', label: 'Plus de 5 ans' },
]

export const PERIODS = [
  { value: 'MONTH', label: 'par mois' },
  { value: 'DAY', label: 'par jour' },
  { value: 'HOUR', label: 'par heure' },
  { value: 'TOTAL', label: 'pour la mission (total)' },
  { value: 'TO_DISCUSS', label: 'à discuter' },
]

export const INTERVIEW_MODES: { value: InterviewMode; label: string }[] = [
  { value: 'IN_PERSON', label: 'En personne' },
  { value: 'PHONE', label: 'Par téléphone' },
  { value: 'ONLINE', label: 'En ligne (lien fourni)' },
]

/** Disponibilités demandées par la phase 6, puis statuts historiques conservés. */
export const AVAILABILITY: { value: AvailabilityStatus; label: string }[] = [
  { value: 'AVAILABLE', label: 'Disponible immédiatement' },
  { value: 'FROM_DATE', label: "Disponible à partir d'une date" },
  { value: 'PART_TIME', label: 'Disponible à temps partiel' },
  { value: 'MISSIONS_ONLY', label: 'Disponible pour des missions ponctuelles' },
  { value: 'BY_APPOINTMENT', label: 'Sur rendez-vous' },
  { value: 'BUSY', label: 'Occupé' },
  { value: 'UNAVAILABLE', label: 'Non disponible' },
]

export const SORTS = [
  { value: 'recent', label: 'Plus récentes' },
  { value: 'deadline', label: 'Date limite proche' },
  { value: 'start', label: 'Début le plus proche' },
  { value: 'compensation', label: 'Rémunération décroissante' },
]
