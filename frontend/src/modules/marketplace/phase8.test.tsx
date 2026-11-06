import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { hasTranslations, translate } from '../../i18n/context'
import { fr } from '../../i18n/fr'
import { makeUser, session, withExistingSession } from '../../test/authFixtures'
import { fakeApi, requests } from '../../test/fakeApi'
import { renderApp } from '../../test/renderApp'
import { page } from '../../test/servicesFixtures'
import type { AdminPlan } from '../../types/admin'
import type { CurrentUser } from '../../types/auth'
import type { Listing, Plan, Transaction } from '../../types/phase8'

const LAZY = { timeout: 10_000 }
const member = makeUser({ first_name: 'Ama' })

const listing = (overrides: Partial<Listing> = {}): Listing => ({
  id: 'l1', kind: 'RENTAL', kind_label: 'Location', title: 'Bétonnière à louer', description: 'Bétonnière électrique en bon état.',
  category: 1, category_name: 'Construction', price: 8000, rental_period: 'DAY', period_label: 'par jour', condition: 'GOOD',
  condition_label: 'Bon état', location: null, location_label: 'Maritime', locality_details: '', cover_url: null, status: 'PUBLISHED',
  status_label: 'Publiée', status_note: '', owner: { id: 'o1', name: 'Kossi Loueur' }, is_mine: false,
  published_at: '2026-11-01T08:00:00Z', created_at: '2026-11-01T08:00:00Z', ...overrides,
})

const plan = (overrides: Partial<Plan> = {}): Plan => ({
  code: 'gratuit', name: 'Gratuit', description: '', feature_list: ['Profil et recherche'], price: 0, duration_days: 3650, audience: '', ...overrides,
})

function signedIn(user: CurrentUser, routes: Parameters<typeof fakeApi>[0] = {}) {
  withExistingSession()
  fakeApi({
    'POST /auth/refresh/': { status: 200, data: session(user) },
    '/messages/unread-count/': { status: 404 },
    '/notifications/unread-count/': { status: 404 },
    '/professions/categories/': { status: 200, data: [{ id: 1, name: 'Construction', slug: 'construction', description: '', icon: '', profession_count: 3 }] },
    '/locations/regions/': { status: 200, data: [] },
    ...routes,
  })
}

describe('Traductions', () => {
  it('se replie sur le français sans jamais inventer de traduction', () => {
    expect(hasTranslations('fr')).toBe(true)
    expect(hasTranslations('ee')).toBe(false)
    expect(hasTranslations('kbp')).toBe(false)
    expect(translate('ee', 'market.title')).toBe(fr['market.title'])
    expect(translate('gej', 'billing.title')).toBe('Abonnements')
  })
})

describe('Marketplace', () => {
  it('affiche les annonces de l’API et transmet les filtres au serveur', async () => {
    fakeApi({
      '/professions/categories/': { status: 200, data: [] },
      '/locations/regions/': { status: 200, data: [] },
      'GET /marketplace/listings/': { status: 200, data: page([listing(), listing({ id: 'l2', kind: 'SALE', kind_label: 'Vente', title: 'Machine à coudre', price: 150000, rental_period: '', period_label: '' })]) },
    })
    const user = userEvent.setup()
    renderApp('/marketplace')
    expect(await screen.findByRole('heading', { level: 1, name: 'Marketplace' }, LAZY)).toBeInTheDocument()
    expect(await screen.findByText('Bétonnière à louer')).toBeInTheDocument()
    expect(screen.getByText('8 000 FCFA par jour')).toBeInTheDocument()
    expect(screen.getByText(/aucun paiement n’est effectué ici/)).toBeInTheDocument()
    await user.selectOptions(screen.getByLabelText('Type'), 'RENTAL')
    await waitFor(() => {
      const last = [...requests].reverse().find((r) => r.url === '/marketplace/listings/')
      expect(last?.params).toMatchObject({ kind: 'RENTAL' })
    })
  })

  it('envoie une demande de réservation et montre le refus du serveur en cas de chevauchement', async () => {
    signedIn(member, {
      'GET /marketplace/listings/l1/': { status: 200, data: listing() },
      'GET /marketplace/listings/l1/availability/': { status: 200, data: { booked: [{ start_date: '2026-12-10', end_date: '2026-12-14' }] } },
      'POST /marketplace/listings/l1/reservations/': { status: 409, data: { code: 'dates_unavailable', message: 'Ces dates ne sont plus disponibles.', fields: {} } },
    })
    const user = userEvent.setup()
    renderApp('/marketplace/l1')
    expect(await screen.findByRole('heading', { level: 1, name: 'Bétonnière à louer' }, LAZY)).toBeInTheDocument()
    expect(await screen.findByText(/du 10\/12\/2026 au 14\/12\/2026/)).toBeInTheDocument()
    await user.type(screen.getByLabelText('Du'), '2026-12-12')
    await user.type(screen.getByLabelText('Au (inclus)'), '2026-12-13')
    await user.click(screen.getByRole('button', { name: 'Envoyer la demande' }))
    expect(await screen.findByText('Ces dates ne sont plus disponibles.')).toBeInTheDocument()
    const post = requests.find((r) => r.method === 'POST' && r.url.endsWith('/reservations/'))
    expect(post?.data).toMatchObject({ start_date: '2026-12-12', end_date: '2026-12-13' })
  })

  it('n’affiche pas de réservation pour une vente ni pour le propriétaire', async () => {
    signedIn(member, { 'GET /marketplace/listings/l1/': { status: 200, data: listing({ kind: 'SALE', kind_label: 'Vente', rental_period: '', period_label: '' }) } })
    renderApp('/marketplace/l1')
    expect(await screen.findByRole('heading', { level: 1, name: 'Bétonnière à louer' }, LAZY)).toBeInTheDocument()
    expect(screen.queryByText('Demander une réservation')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Contacter le propriétaire' })).toBeInTheDocument()
  })
})

describe('Abonnements et paiements', () => {
  const free = plan()
  const paid = plan({ code: 'pro', name: 'Pro', price: 5000, duration_days: 30, feature_list: ['Annonces mises en avant'] })

  it('sans prestataire : message explicite et formule payante non activable', async () => {
    signedIn(member, {
      'GET /billing/status/': { status: 200, data: { provider: 'none', enabled: false, test_mode: false, message: '' } },
      'GET /billing/plans/': { status: 200, data: [free, paid] },
      'GET /billing/subscription/': { status: 200, data: { current: null, history: [] } },
    })
    renderApp('/subscriptions')
    expect(await screen.findByText(/Le paiement en ligne n’est pas encore activé/, undefined, LAZY)).toBeInTheDocument()
    const buttons = await screen.findAllByRole('button', { name: 'Choisir cette formule' })
    expect(buttons[0]).toBeEnabled() // formule gratuite
    expect(buttons[1]).toBeDisabled() // formule payante : aucun paiement simulé
    expect(screen.getByText('Paiement indisponible pour le moment.')).toBeInTheDocument()
  })

  it('en environnement de test : transaction étiquetée TEST et confirmation de test', async () => {
    const tx: Transaction = {
      id: 't1', reference: 'TXABC', plan_name: 'Pro', amount: 5000, currency: 'XOF', status: 'PENDING', status_label: 'En attente',
      provider: 'test', is_test: true, failure_reason: '', created_at: '2026-11-05T08:00:00Z', settled_at: null,
    }
    signedIn(member, {
      'GET /billing/status/': { status: 200, data: { provider: 'test', enabled: true, test_mode: true, message: '' } },
      'GET /billing/plans/': { status: 200, data: [paid] },
      'GET /billing/subscription/': { status: 200, data: { current: null, history: [] } },
      'POST /billing/subscribe/': { status: 201, data: { transaction: tx, subscription: null } },
      'POST /billing/transactions/t1/test-confirm/': { status: 200, data: { ...tx, status: 'SUCCEEDED', status_label: 'Réussie' } },
    })
    const user = userEvent.setup()
    renderApp('/subscriptions')
    expect(await screen.findByText(/ENVIRONNEMENT DE TEST/, undefined, LAZY)).toBeInTheDocument()
    await user.click(await screen.findByRole('button', { name: 'Choisir cette formule' }))
    const subscribe = await waitFor(() => requests.find((r) => r.url === '/billing/subscribe/')!)
    expect(subscribe.data).toEqual({ plan: 'pro' }) // jamais de montant envoyé par le client
    expect(subscribe.headers['Idempotency-Key'] ?? subscribe.headers['idempotency-key']).toBeTruthy()
    await user.click(await screen.findByRole('button', { name: 'Simuler un paiement réussi' }))
    await waitFor(() => expect(requests.some((r) => r.url === '/billing/transactions/t1/test-confirm/')).toBe(true))
  })

  it('liste les transactions de l’utilisateur avec la mention TEST', async () => {
    signedIn(member, {
      'GET /billing/transactions/': {
        status: 200,
        data: page([{ id: 't1', reference: 'TXABC', plan_name: 'Pro', amount: 5000, currency: 'XOF', status: 'SUCCEEDED', status_label: 'Réussie', provider: 'test', is_test: true, failure_reason: '', created_at: '2026-11-05T08:00:00Z', settled_at: null }]),
      },
    })
    renderApp('/transactions')
    expect(await screen.findByText('Réf. TXABC', { exact: false }, LAZY)).toBeInTheDocument()
    expect(screen.getByText('TEST')).toBeInTheDocument()
  })
})

describe('Assistant', () => {
  it('annonce clairement que l’assistant n’est pas configuré et ne simule aucune réponse', async () => {
    signedIn(member, {
      'GET /ai/status/': { status: 200, data: { assistant: false, transcription: false, provider: 'none', message: 'Aucun fournisseur configuré.' } },
      'GET /ai/recommendations/': { status: 200, data: { personalized: false, reasons: ['Complétez votre profil.'], jobs: [], trainings: [], listings: [] } },
    })
    renderApp('/assistant')
    expect(await screen.findByText('Aucun fournisseur configuré.', undefined, LAZY)).toBeInTheDocument()
    expect(screen.queryByLabelText('Votre question')).not.toBeInTheDocument()
    expect(screen.getByText(/La recherche vocale n’est pas disponible/)).toBeInTheDocument()
  })

  it('affiche les résultats réels de la recherche en langage naturel', async () => {
    signedIn(member, {
      'GET /ai/status/': { status: 200, data: { assistant: false, transcription: false, provider: 'none', message: '' } },
      'GET /ai/recommendations/': { status: 200, data: { personalized: false, reasons: [], jobs: [], trainings: [], listings: [] } },
      'GET /ai/search/': {
        status: 200,
        data: {
          query: 'couturier', interpreted: { mode: 'keywords', keywords: ['couturier'], sources: ['jobs'] }, total: 1,
          results: { professionals: [], trainings: [], listings: [], jobs: [{ type: 'job', id: 'j1', title: 'Couturier pour atelier', subtitle: 'CDD', link: '/emplois/j1' }] },
        },
      },
    })
    const user = userEvent.setup()
    renderApp('/assistant')
    await user.type(await screen.findByLabelText('Que cherchez-vous ?', undefined, LAZY), 'je cherche un couturier')
    await user.click(screen.getByRole('button', { name: 'Rechercher' }))
    expect(await screen.findByRole('link', { name: /Couturier pour atelier/ })).toHaveAttribute('href', '/emplois/j1')
    expect(screen.getByText(/mots-clés retenus : couturier/)).toBeInTheDocument()
  })
})

describe('Administration des abonnements', () => {
  it('liste les formules et envoie les modifications au serveur', async () => {
    const adminPlan: AdminPlan = { id: 1, code: 'pro', name: 'Pro', description: '', features: '', price: 5000, duration_days: 30, audience: '', display_order: 0, is_active: true, subscribers: 3 }
    signedIn(makeUser({ is_platform_admin: true }), {
      'GET /admin/plans/': { status: 200, data: page([adminPlan]) },
      'PATCH /admin/plans/1/': { status: 200, data: { ...adminPlan, is_active: false } },
    })
    const user = userEvent.setup()
    renderApp('/admin-dashboard/plans')
    expect(await screen.findByText('Pro', undefined, LAZY)).toBeInTheDocument()
    expect(screen.getByText('Proposée')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Retirer' }))
    await waitFor(() => {
      const patch = requests.find((r) => r.method === 'PATCH' && r.url === '/admin/plans/1/')
      expect(patch?.data).toEqual({ is_active: false })
    })
  })
})
