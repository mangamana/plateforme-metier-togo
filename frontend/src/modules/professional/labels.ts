/**
 * Libellés des valeurs fixes définies par le modèle de données (niveaux, statuts, modes).
 * Les référentiels administrables (métiers, compétences, langues, localités) viennent de l'API.
 */
import type {
  AvailabilityStatus,
  LanguageLevel,
  LocationPrecision,
  OrganizationType,
  PricingMode,
  SkillLevel,
  TrainingFormat,
} from '../../types/profile'

export const SKILL_LEVELS: { value: SkillLevel; label: string }[] = [
  { value: 'BEGINNER', label: 'Débutant' },
  { value: 'INTERMEDIATE', label: 'Intermédiaire' },
  { value: 'ADVANCED', label: 'Avancé' },
  { value: 'EXPERT', label: 'Expert' },
]

export const LANGUAGE_LEVELS: { value: LanguageLevel; label: string }[] = [
  { value: 'BASIC', label: 'Notions' },
  { value: 'INTERMEDIATE', label: 'Intermédiaire' },
  { value: 'FLUENT', label: 'Courant' },
  { value: 'NATIVE', label: 'Langue maternelle' },
]

export const AVAILABILITY_OPTIONS: { value: AvailabilityStatus; label: string }[] = [
  { value: 'AVAILABLE', label: 'Disponible immédiatement' },
  { value: 'FROM_DATE', label: "Disponible à partir d'une date" },
  { value: 'PART_TIME', label: 'Disponible à temps partiel' },
  { value: 'MISSIONS_ONLY', label: 'Disponible pour des missions ponctuelles' },
  { value: 'BUSY', label: 'Occupé' },
  { value: 'BY_APPOINTMENT', label: 'Sur rendez-vous' },
  { value: 'UNAVAILABLE', label: 'Indisponible' },
]

export const PRICING_MODES: { value: PricingMode; label: string }[] = [
  { value: 'ON_QUOTE', label: 'Sur devis' },
  { value: 'FIXED', label: 'Forfait' },
  { value: 'HOURLY', label: "À l'heure" },
  { value: 'DAILY', label: 'À la journée' },
]

export const LOCATION_PRECISIONS: { value: LocationPrecision; label: string }[] = [
  { value: 'REGION', label: 'Région seulement' },
  { value: 'PREFECTURE', label: 'Jusqu’à la préfecture' },
  { value: 'COMMUNE', label: 'Jusqu’à la commune (recommandé)' },
  { value: 'QUARTER', label: 'Jusqu’au quartier ou village' },
]

export const ORGANIZATION_TYPES: { value: OrganizationType; label: string }[] = [
  { value: 'WORKSHOP', label: 'Atelier' },
  { value: 'COMPANY', label: 'Entreprise' },
  { value: 'TRAINING_CENTER', label: 'Centre de formation' },
  { value: 'ASSOCIATION', label: 'Association' },
  { value: 'COOPERATIVE', label: 'Coopérative' },
  { value: 'OTHER', label: 'Autre' },
]

export const TRAINING_FORMATS: { value: TrainingFormat; label: string }[] = [
  { value: 'IN_PERSON', label: 'Présentiel' },
  { value: 'ONLINE', label: 'En ligne' },
  { value: 'HYBRID', label: 'Hybride' },
]
