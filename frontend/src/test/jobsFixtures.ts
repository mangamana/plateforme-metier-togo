import type {
  Interview,
  JobApplication,
  ManagedOpportunity,
  OpportunityCard,
  OpportunityDetail,
  RecruiterApplication,
} from '../types/jobs'
import { noReputation } from './servicesFixtures'

export const OFFER_ID = '77777777-7777-4777-8777-777777777777'
export const JOB_APPLICATION_ID = '88888888-8888-4888-8888-888888888888'
export const INTERVIEW_ID = '99999999-9999-4999-8999-999999999999'

export function makeOfferCard(overrides: Partial<OpportunityCard> = {}): OpportunityCard {
  return {
    id: OFFER_ID,
    slug: 'menuisier-qualifie',
    kind: 'JOB',
    opportunity_type: 'FIXED_TERM',
    type_label: 'Emploi à durée déterminée',
    title: 'Menuisier qualifié pour atelier',
    category: { id: 1, name: 'Construction' },
    profession: null,
    poster: { kind: 'organization', name: 'Atelier Kara Bois', slug: 'atelier-kara-bois', verified: false },
    work_mode: 'IN_PERSON',
    work_mode_label: 'Présentiel',
    experience: 'JUNIOR',
    experience_label: 'Moins de 2 ans',
    positions: 2,
    compensation: { min: 80000, max: 120000, period: 'MONTH', label: '80 000 – 120 000 FCFA par mois' },
    is_urgent: false,
    start_date: '2026-12-01',
    end_date: '2027-06-01',
    application_deadline: '2026-11-25',
    location_label: 'Kara',
    status: 'PUBLISHED',
    status_label: 'Publiée',
    published_at: '2026-11-04T08:00:00Z',
    skills: ['Ponçage'],
    notice: '',
    ...overrides,
  }
}

export function makeOfferDetail(overrides: Partial<OpportunityDetail> = {}): OpportunityDetail {
  return {
    ...makeOfferCard(),
    description: 'Nous recherchons un menuisier pour fabriquer des meubles sur mesure.',
    qualifications: '',
    conditions: '',
    selection_process: 'Entretien puis essai.',
    work_period: '',
    estimated_duration: '',
    start_time: null,
    end_time: null,
    my_application: null,
    apply_blocked_reason: null,
    skills_detail: [{ id: 5, name: 'Ponçage' }],
    address_details: '',
    poster_about: '',
    ...overrides,
  }
}

export function makeManagedOffer(overrides: Partial<ManagedOpportunity> = {}): ManagedOpportunity {
  return {
    ...makeOfferDetail(),
    applications_total: 3,
    pending_total: 2,
    accepted_total: 0,
    allowed_actions: ['edit', 'suspend', 'fill', 'cancel'],
    publication_errors: {},
    skill_ids: [5],
    location: null,
    locality_details: 'Kara',
    status_note: '',
    suspended_by_admin: false,
    created_at: '2026-11-03T08:00:00Z',
    updated_at: '2026-11-03T08:00:00Z',
    ...overrides,
  }
}

export function makeInterview(overrides: Partial<Interview> = {}): Interview {
  return {
    id: INTERVIEW_ID,
    application: JOB_APPLICATION_ID,
    scheduled_at: '2026-11-20T09:00:00Z',
    duration_minutes: 30,
    mode: 'IN_PERSON',
    mode_label: 'En personne',
    location_or_link: 'Atelier, Kara',
    message: 'Venez avec vos réalisations.',
    candidate_message: '',
    status: 'PROPOSED',
    status_label: 'Proposé',
    context: { application: JOB_APPLICATION_ID, opportunity_id: OFFER_ID, opportunity_title: 'Menuisier qualifié pour atelier', candidate: 'Kodjo Candidat' },
    allowed_actions: ['accept', 'decline', 'change'],
    created_at: '2026-11-04T09:00:00Z',
    ...overrides,
  }
}

export function makeJobApplication(overrides: Partial<JobApplication> = {}): JobApplication {
  return {
    id: JOB_APPLICATION_ID,
    opportunity: {
      id: OFFER_ID, title: 'Menuisier qualifié pour atelier', kind: 'JOB', type_label: 'Emploi à durée déterminée',
      status: 'PUBLISHED', status_label: 'Publiée', poster_name: 'Atelier Kara Bois', start_date: '2026-12-01', application_deadline: '2026-11-25',
    },
    status: 'SENT',
    status_label: 'Envoyée',
    message: 'Je suis menuisier depuis 5 ans.',
    has_cv: false,
    cv_name: '',
    decision_message: '',
    decided_at: null,
    interviews: [],
    allowed_actions: ['withdraw'],
    conversation_id: null,
    created_at: '2026-11-05T08:00:00Z',
    updated_at: '2026-11-05T08:00:00Z',
    ...overrides,
  }
}

export function makeRecruiterApplication(overrides: Partial<RecruiterApplication> = {}): RecruiterApplication {
  return {
    ...makeJobApplication({ allowed_actions: ['review', 'shortlist', 'accept', 'reject', 'interview'] }),
    recruiter_note: '',
    applicant: {
      id: 'applicant-1',
      name: 'Kodjo Candidat',
      phone_number: null,
      profile: { slug: 'kodjo-menuisier', title: 'Menuisier', location: 'Kara', availability: 'Disponible immédiatement', reputation: noReputation },
    },
    ...overrides,
  }
}
