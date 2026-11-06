import type {
  AcquiredSkill,
  Application,
  ManagedTraining,
  ManagerApplication,
  TrainingCard,
  TrainingDetail,
  TrainingModule,
} from '../types/training'
import { makeUser } from './authFixtures'

export const TRAINING_ID = '55555555-5555-4555-8555-555555555555'
export const APPLICATION_ID = '66666666-6666-4666-8666-666666666666'

export const learnerUser = makeUser({
  roles: [
    { code: 'CLIENT', name: 'Client', assignment_policy: 'SELF_SERVICE', granted_at: '2026-10-31T08:00:00Z' },
    { code: 'LEARNER', name: 'Apprenant', assignment_policy: 'SELF_SERVICE', granted_at: '2026-10-31T08:00:00Z' },
  ],
})
export const trainerUser = makeUser({
  roles: [
    { code: 'CLIENT', name: 'Client', assignment_policy: 'SELF_SERVICE', granted_at: '2026-10-31T08:00:00Z' },
    { code: 'TRAINER', name: 'Formateur indépendant', assignment_policy: 'SELF_SERVICE', granted_at: '2026-10-31T08:00:00Z' },
  ],
})

export function makeTrainingCard(overrides: Partial<TrainingCard> = {}): TrainingCard {
  return {
    id: TRAINING_ID,
    slug: 'initiation-a-la-couture',
    title: 'Initiation à la couture sur mesure',
    category: { id: 1, name: 'Artisanat et textile' },
    profession: { id: 3, name: 'Couturier / Couturière' },
    provider: { kind: 'trainer', name: 'Kossi A.', id: 'trainer-1', logo: null, verified: false },
    level: 'BEGINNER',
    level_label: 'Débutant',
    training_type: 'WORKSHOP',
    training_type_label: 'Formation pratique en atelier',
    modality: 'IN_PERSON',
    modality_label: 'Présentiel',
    price: 25000,
    is_free: false,
    duration_hours: 60,
    duration_label: '2 mois',
    start_date: '2026-12-01',
    end_date: '2027-01-30',
    registration_deadline: null,
    capacity: 10,
    seats_left: 4,
    status: 'PUBLISHED',
    status_label: 'Publiée',
    location_label: 'Maritime',
    cover_image: null,
    skills: ['Patronage'],
    published_at: '2026-11-01T08:00:00Z',
    ...overrides,
  }
}

export function makeTrainingDetail(overrides: Partial<TrainingDetail> = {}): TrainingDetail {
  return {
    ...makeTrainingCard(),
    description: 'Apprenez à couper, assembler et finir des vêtements sur mesure.',
    objectives: 'Réaliser une chemise.',
    prerequisites: 'Aucun',
    program: 'Semaine 1 : mesures. Semaine 2 : coupe.',
    conditions: '',
    address: 'Atelier Kossi, Bè',
    images: [],
    trainer: { id: 'trainer-1', name: 'Kossi A.', presentation: 'Couturier depuis 12 ans.', teaching_years: 5, professional_slug: null, reputation: null },
    center: null,
    my_application: null,
    apply_blocked_reason: null,
    skills_detail: [{ id: 7, name: 'Patronage' }],
    ...overrides,
  }
}

export function makeManagedTraining(overrides: Partial<ManagedTraining> = {}): ManagedTraining {
  return {
    ...makeTrainingDetail(),
    accepted_total: 1,
    pending_total: 2,
    allowed_actions: ['edit', 'suspend', 'cancel', 'start'],
    publication_errors: {},
    can_edit: true,
    trainer_id: 'trainer-1',
    status_note: '',
    skill_ids: [7],
    location: null,
    locality_details: '',
    open_reports: 0,
    created_at: '2026-10-31T08:00:00Z',
    updated_at: '2026-10-31T08:00:00Z',
    ...overrides,
  }
}

export function makeApplication(overrides: Partial<Application> = {}): Application {
  return {
    id: APPLICATION_ID,
    training: {
      id: TRAINING_ID, title: 'Initiation à la couture sur mesure', slug: 'initiation-a-la-couture', status: 'PUBLISHED',
      status_label: 'Publiée', provider_name: 'Kossi A.', start_date: '2026-12-01', end_date: '2027-01-30', modality: 'IN_PERSON', duration_hours: 60,
    },
    status: 'PENDING',
    status_label: 'En attente',
    motivation: 'Je veux ouvrir mon atelier.',
    experience: '',
    availability_note: '',
    decision_note: '',
    trainer_remarks: '',
    decided_at: null,
    completed_at: null,
    progress: null,
    certificate_id: null,
    acquired_skills: [],
    waitlist_position: null,
    allowed_actions: ['cancel'],
    created_at: '2026-11-02T08:00:00Z',
    updated_at: '2026-11-02T08:00:00Z',
    ...overrides,
  }
}

export function makeManagerApplication(overrides: Partial<ManagerApplication> = {}): ManagerApplication {
  return {
    ...makeApplication({ allowed_actions: ['review', 'accept', 'waitlist', 'reject'] }),
    learner: { id: 'learner-1', name: 'Ama Dosseh', phone_number: null },
    attendance: { present: 0, late: 0, absent: 0, excused: 0, sessions: 0 },
    ...overrides,
  }
}

export function makeModule(overrides: Partial<TrainingModule> = {}): TrainingModule {
  return {
    id: 'm1', title: 'Prise de mesures', description: '', objectives: '', position: 1, estimated_minutes: 90,
    resources: '', status: 'AVAILABLE', status_label: 'Disponible', completed: false, ...overrides,
  }
}

export function makeSkill(overrides: Partial<AcquiredSkill> = {}): AcquiredSkill {
  return {
    id: 1, skill: 7, skill_name: 'Patronage', training: TRAINING_ID, training_title: 'Initiation à la couture sur mesure',
    provider_name: 'Kossi A.', level: 'BEGINNER', level_label: 'Débutant', acquired_at: '2026-12-20', is_public: false, ...overrides,
  }
}
