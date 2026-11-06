import { setSessionHint } from '../services/session'
import type { CurrentUser, Role, SessionResponse } from '../types/auth'

export function makeUser(overrides: Partial<CurrentUser> = {}): CurrentUser {
  return {
    id: '4f1c7a3e-0000-4000-8000-000000000001',
    first_name: 'Ama',
    last_name: 'Mensah',
    display_name: '',
    phone_number: '+22890123456',
    email: null,
    phone_verified: true,
    email_verified: false,
    roles: [{ code: 'CLIENT', name: 'Client', assignment_policy: 'SELF_SERVICE', granted_at: '2026-10-31T08:00:00Z' }],
    is_platform_admin: false,
    date_joined: '2026-10-31T08:00:00Z',
    ...overrides,
  }
}

export function session(user: CurrentUser = makeUser(), access = 'access-1'): SessionResponse {
  return { access, access_expires_in: 600, user }
}

/** Simule un navigateur ayant déjà une session : AuthProvider la restaurera via /auth/refresh/. */
export function withExistingSession(): void {
  setSessionHint(true)
}

export const ROLES: Role[] = [
  { code: 'CLIENT', name: 'Client', description: 'Recherche des services.', assignment_policy: 'SELF_SERVICE' },
  { code: 'LEARNER', name: 'Apprenant', description: 'Suit des formations.', assignment_policy: 'SELF_SERVICE' },
  {
    code: 'RECRUITER',
    name: 'Entreprise / recruteur',
    description: "Publie des offres d'emploi.",
    assignment_policy: 'REQUIRES_APPROVAL',
  },
  { code: 'ADMIN', name: 'Administrateur', description: 'Administre.', assignment_policy: 'ADMIN_ONLY' },
]

export const emptyPage = { count: 0, next: null, previous: null, results: [] }
