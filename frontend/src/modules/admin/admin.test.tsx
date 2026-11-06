import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { makeUser, session, withExistingSession } from '../../test/authFixtures'
import { fakeApi, requests } from '../../test/fakeApi'
import { renderApp } from '../../test/renderApp'
import { page } from '../../test/servicesFixtures'
import type { DashboardData, AdminUser, VerificationItem } from '../../types/admin'
import type { CurrentUser } from '../../types/auth'

const LAZY = { timeout: 10_000 }
const adminUser = makeUser({ is_platform_admin: true, first_name: 'Super' })
const ordinaryUser = makeUser({ first_name: 'Ama' })

const dashboard: DashboardData = {
  period: { granularity: 'month', start: '2026-01-01', end: '2026-10-31' },
  totals: {
    users: 128, new_users: 9, professionals: 40, clients: 70, trainers: 6, training_centers: 2, companies: 5,
    trainings_published: 11, jobs_published: 14, missions_published: 3, service_requests: 55, applications: 31,
    reviews_published: 20, open_reports: 4, pending_verifications: 7, pending_moderation: 2,
  },
  charts: {
    registrations: [{ date: '2026-09-01', count: 5 }, { date: '2026-10-01', count: 9 }],
    trainings: [], opportunities: [], service_requests: [], applications: [],
    profiles_by_role: [{ role: 'PROFESSIONAL', label: 'Professionnels', count: 40 }],
    professionals_by_region: [{ region: 'Maritime', count: 25 }],
  },
  activity: { new_requests: 3, new_trainings: 1, new_opportunities: 2, new_applications: 4, new_reviews: 1 },
}

const row = (overrides: Partial<AdminUser> = {}): AdminUser => ({
  id: 'u1', phone_number: '+22890000001', first_name: 'Yawo', last_name: 'Agbeko', display_name: '', email: null,
  is_active: true, is_superuser: false, phone_verified: true, date_joined: '2026-10-01T08:00:00Z',
  roles: [{ code: 'CLIENT', name: 'Client' }], ...overrides,
})

const verification = (overrides: Partial<VerificationItem> = {}): VerificationItem => ({
  id: 'v1', kind: 'IDENTITY', kind_label: 'Identité', status: 'PENDING', status_label: 'En attente',
  applicant: { id: 'u1', name: 'Yawo Agbeko', phone_number: '+22890000001' }, subject: 'Yawo Agbeko', message: '',
  requested_info: '', decision_note: '',
  documents: [{ id: 'd1', label: 'Pièce', original_name: 'cni.webp', content_type: 'image/webp', size_bytes: 2048 }],
  events: [], allowed_actions: ['start_review', 'validate', 'reject'], created_at: '2026-10-30T08:00:00Z',
  updated_at: '2026-10-30T08:00:00Z', ...overrides,
})

function signedIn(user: CurrentUser, routes: Parameters<typeof fakeApi>[0] = {}) {
  withExistingSession()
  fakeApi({
    'POST /auth/refresh/': { status: 200, data: session(user) },
    '/messages/unread-count/': { status: 404 },
    '/notifications/unread-count/': { status: 404 },
    '/professions/categories/': { status: 200, data: [] },
    '/locations/regions/': { status: 200, data: [] },
    ...routes,
  })
}

describe('Super Dashboard — accès', () => {
  it('refuse l’accès à un utilisateur ordinaire, sans appel d’API d’administration', async () => {
    signedIn(ordinaryUser)
    renderApp('/admin-dashboard')
    await waitFor(() => expect(screen.queryByRole('heading', { name: 'Tableau de bord' })).not.toBeInTheDocument(), LAZY)
    expect(await screen.findByRole('heading', { level: 1 }, LAZY)).toBeInTheDocument()
    expect(requests.some((r) => r.url.startsWith('/admin/'))).toBe(false)
  })

  it('redirige un visiteur non connecté vers la connexion', async () => {
    fakeApi({ 'POST /auth/refresh/': { status: 401, data: { code: 'not_authenticated', message: 'Non connecté.', fields: {} } } })
    renderApp('/admin-dashboard/users')
    expect(await screen.findByRole('heading', { level: 1, name: /Connexion|Se connecter/ }, LAZY)).toBeInTheDocument()
    expect(requests.some((r) => r.url.startsWith('/admin/'))).toBe(false)
  })
})

describe('Super Dashboard — navigation et tableau de bord', () => {
  it('affiche la navigation latérale et les statistiques réelles de l’API', async () => {
    signedIn(adminUser, { 'GET /admin/dashboard/': { status: 200, data: dashboard } })
    renderApp('/admin-dashboard')
    const nav = await screen.findByRole('navigation', { name: 'Administration' }, LAZY)
    for (const label of ['Utilisateurs', 'Rôles', 'Vérifications', 'Modération', 'Signalements', 'Journal d’audit', 'Paramètres']) {
      expect(within(nav).getByRole('link', { name: label })).toBeInTheDocument()
    }
    expect(await screen.findByText('128')).toBeInTheDocument()
    expect(screen.getByText('Évolution des inscriptions')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Inscriptions/ })).toBeInTheDocument()
  })

  it('transmet la granularité choisie au serveur', async () => {
    signedIn(adminUser, { 'GET /admin/dashboard/': { status: 200, data: dashboard } })
    const user = userEvent.setup()
    renderApp('/admin-dashboard')
    await user.selectOptions(await screen.findByLabelText('Granularité', undefined, LAZY), 'week')
    await waitFor(() => {
      const last = [...requests].reverse().find((r) => r.url === '/admin/dashboard/')
      expect(last?.params).toMatchObject({ period: 'week' })
    })
  })

  it('affiche une erreur claire quand l’API refuse', async () => {
    signedIn(adminUser, {
      'GET /admin/dashboard/': { status: 403, data: { code: 'permission_denied', message: 'Accès refusé.', fields: {} } },
    })
    renderApp('/admin-dashboard')
    expect(await screen.findByText(/Accès refusé/, undefined, LAZY)).toBeInTheDocument()
  })
})

describe('Super Dashboard — utilisateurs', () => {
  it('liste les comptes et transmet la recherche au serveur', async () => {
    signedIn(adminUser, {
      '/admin/roles/': { status: 200, data: [] },
      'GET /admin/users/': { status: 200, data: page([row(), row({ id: 'u2', first_name: 'Afi', last_name: 'Kossi', is_active: false })]) },
    })
    const user = userEvent.setup()
    renderApp('/admin-dashboard/users')
    expect(await screen.findByRole('link', { name: 'Yawo Agbeko' }, LAZY)).toHaveAttribute('href', '/admin-dashboard/users/u1')
    expect(screen.getByText('Suspendu')).toBeInTheDocument()
    await user.type(screen.getByLabelText('Rechercher (nom, téléphone, e-mail)'), 'kossi')
    await waitFor(() => {
      const last = [...requests].reverse().find((r) => r.url === '/admin/users/')
      expect(last?.params).toMatchObject({ q: 'kossi' })
    })
  })
})

describe('Super Dashboard — vérifications', () => {
  it('liste les dossiers et affiche le statut', async () => {
    signedIn(adminUser, {
      'GET /admin/verifications/': { status: 200, data: page([verification()]) },
    })
    renderApp('/admin-dashboard/verifications')
    expect(await screen.findByText('Identité — Yawo Agbeko', undefined, LAZY)).toBeInTheDocument()
    expect(screen.getAllByText('En attente').length).toBeGreaterThan(0)
  })
})

describe('Super Dashboard — paramètres', () => {
  it('lit les paramètres non sensibles de la plateforme', async () => {
    signedIn(adminUser, {
      'GET /admin/settings/': {
        status: 200,
        data: {
          platform_name: 'Artimets', contact_email: '', contact_phone: '', public_message: '', maintenance_mode: false,
          maintenance_message: '', require_training_approval: null, require_job_approval: null, logo: null,
          updated_at: '2026-10-31T08:00:00Z',
        },
      },
    })
    renderApp('/admin-dashboard/settings')
    expect(await screen.findByDisplayValue('Artimets', undefined, LAZY)).toBeInTheDocument()
    expect(screen.queryByText(/SECRET_KEY|mot de passe de la base/i)).not.toBeInTheDocument()
  })
})

describe('Mes vérifications', () => {
  it('permet de déposer une demande et affiche les justificatifs privés', async () => {
    signedIn(ordinaryUser, {
      'GET /verifications/': { status: 200, data: [verification({ applicant: { id: 'u9', name: 'Ama' } })] },
      'POST /verifications/': { status: 201, data: verification() },
    })
    const user = userEvent.setup()
    renderApp('/mes-verifications')
    expect(await screen.findByRole('heading', { level: 1, name: 'Mes vérifications' }, LAZY)).toBeInTheDocument()
    expect(await screen.findByText('cni.webp')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Envoyer la demande' }))
    await waitFor(() => {
      const post = requests.find((r) => r.method === 'POST' && r.url === '/verifications/')
      expect(post?.data).toMatchObject({ kind: 'IDENTITY' })
    })
  })
})
