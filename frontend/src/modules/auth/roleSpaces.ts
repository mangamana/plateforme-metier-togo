import {
  BadgeCheck,
  Briefcase,
  Building2,
  GraduationCap,
  Hammer,
  Presentation,
  Search,
  ShieldCheck,
  ShieldHalf,
  type LucideIcon,
} from 'lucide-react'
import { paths } from '../../routes/paths'
import type { RoleCode } from '../../types/auth'

/**
 * Présentation des espaces par rôle. Les tableaux de bord métier seront construits
 * dans les phases suivantes : la page l'indique explicitement (aucun outil fictif).
 */
export const ROLE_SPACES: Record<RoleCode, { icon: LucideIcon; label: string; upcoming: string; path?: string }> = {
  CLIENT: {
    icon: Search,
    label: 'Espace client',
    upcoming: 'Recherche de professionnels par métier, quartier et disponibilité.',
    path: paths.myRequests,
  },
  PROFESSIONAL: {
    icon: Hammer,
    label: 'Espace professionnel',
    upcoming: 'Recherche de formations et de missions complémentaires.',
    path: paths.professionalSpace,
  },
  TRAINER: {
    icon: Presentation,
    label: 'Espace formateur',
    upcoming: 'Statistiques de performance avancées.',
    path: paths.trainerSpace,
  },
  LEARNER: {
    icon: GraduationCap,
    label: 'Espace apprenant',
    upcoming: 'Recommandations de formations selon votre profil.',
    path: paths.learnerSpace,
  },
  TRAINING_CENTER: {
    icon: Building2,
    label: 'Espace centre de formation',
    upcoming: 'Statistiques détaillées par programme.',
    path: paths.centerSpace,
  },
  RECRUITER: {
    icon: Briefcase,
    label: 'Espace recruteur',
    upcoming: 'Statistiques détaillées par offre.',
    path: paths.recruiterSpace,
  },
  VERIFICATION_AGENT: {
    icon: BadgeCheck,
    label: 'Espace vérification',
    upcoming: 'File des justificatifs à examiner et décisions motivées.',
  },
  MODERATOR: {
    icon: ShieldHalf,
    label: 'Espace modération',
    upcoming: 'Traitement des signalements et des avis.',
  },
  ADMIN: {
    icon: ShieldCheck,
    label: 'Administration',
    upcoming: 'Utilisateurs, référentiels et statistiques (examen des demandes de rôle disponible).',
  },
}
