import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { makeUser, session, withExistingSession } from '../../test/authFixtures'
import { fakeApi, requests } from '../../test/fakeApi'
import { renderApp } from '../../test/renderApp'
import { page } from '../../test/servicesFixtures'
import type { CurrentUser } from '../../types/auth'
import type { DomesticOffer, Property, Visit } from '../../types/phase9'
import { prettyPhone } from '../domestic/phone'

const LAZY = { timeout: 10_000 }
const member = makeUser({ first_name: 'Ama' })

const property = (overrides: Partial<Property> = {}): Property => ({
  id: 'p1', offer: 'RENT', offer_label: 'À louer', property_type: 'HOUSE', type_label: 'Maison', title: 'Maison de 3 chambres à Agoè',
  description: 'Belle maison avec cour, eau et électricité.', price: 75000, deposit_months: 2, bedrooms: 3, bathrooms: 2, surface_m2: 120,
  furnished: false, has_water: true, has_electricity: true, location: null, location_label: 'Maritime', neighborhood: 'Agoè',
  address_details: '', available_from: null, photos: [], cover_url: null, status: 'PUBLISHED', status_label: 'Publiée', status_note: '',
  owner: { id: 'o1', name: 'Kossi Bailleur' }, is_mine: false, published_at: '2026-11-10T08:00:00Z', created_at: '2026-11-10T08:00:00Z', ...overrides,
})

const offer = (overrides: Partial<DomesticOffer> = {}): DomesticOffer => ({
  id: 'd1', provider_type: 'PERSON', provider_label: 'Personne', display_name: 'Ama, ménagère expérimentée', services: ['HOUSEKEEPING', 'COOKING'],
  service_labels: ['Ménage et entretien', 'Cuisine'], description: '', experience_years: 8, availability: 'DAILY', availability_label: 'Tous les jours (rentre le soir)',
  expected_pay: 40000, pay_period: 'MONTH', pay_label: '40000 FCFA par mois', location: null, location_label: '', neighborhood: 'Bè', languages: 'Français, Éwé',
  has_whatsapp: true, contact_phone: '', phone_hint: '+228 •• •• 56', phone_visible: false, status: 'PUBLISHED', status_label: 'Publiée', status_note: '',
  is_mine: false, created_at: '2026-11-10T08:00:00Z', ...overrides,
})

function signedIn(user: CurrentUser, routes: Parameters<typeof fakeApi>[0] = {}) {
  withExistingSession()
  fakeApi({
    'POST /auth/refresh/': { status: 200, data: session(user) },
    '/messages/unread-count/': { status: 404 },
    '/notifications/unread-count/': { status: 404 },
    '/locations/regions/': { status: 200, data: [] },
    ...routes,
  })
}

describe('Logements', () => {
  it('affiche les logements de l’API et transmet les choix au serveur', async () => {
    fakeApi({
      '/locations/regions/': { status: 200, data: [] },
      'GET /housing/properties/': { status: 200, data: page([property(), property({ id: 'p2', offer: 'SALE', offer_label: 'À vendre', type_label: 'Terrain', title: 'Terrain de 600 m² à Kara', price: 9000000, bedrooms: 0 })]) },
    })
    const user = userEvent.setup()
    renderApp('/logements')
    expect(await screen.findByRole('heading', { level: 1, name: 'Maisons à louer ou à vendre' }, LAZY)).toBeInTheDocument()
    expect(await screen.findByText('Maison de 3 chambres à Agoè')).toBeInTheDocument()
    expect(screen.getByText('75 000 FCFA par mois')).toBeInTheDocument()
    await user.selectOptions(screen.getByLabelText('Je cherche à'), 'RENT')
    await waitFor(() => {
      const last = [...requests].reverse().find((r) => r.url === '/housing/properties/')
      expect(last?.params).toMatchObject({ offer: 'RENT' })
    })
  })

  it('envoie une demande de visite et montre le refus du serveur pour un créneau pris', async () => {
    signedIn(member, {
      'GET /housing/properties/p1/': { status: 200, data: property() },
      'POST /housing/properties/p1/visits/': { status: 409, data: { code: 'slot_unavailable', message: 'Ce créneau est déjà pris. Choisissez une autre heure.', fields: {} } },
    })
    const user = userEvent.setup()
    renderApp('/logements/p1')
    expect(await screen.findByRole('heading', { level: 1, name: 'Maison de 3 chambres à Agoè' }, LAZY)).toBeInTheDocument()
    await user.type(screen.getByLabelText('Jour et heure'), '2030-05-12T10:00')
    await user.click(screen.getByRole('button', { name: 'Envoyer ma demande de visite' }))
    expect(await screen.findByText('Ce créneau est déjà pris. Choisissez une autre heure.')).toBeInTheDocument()
    const post = requests.find((r) => r.method === 'POST' && r.url.endsWith('/visits/'))
    expect(post?.data).toMatchObject({ scheduled_at: expect.stringContaining('2030-05-12') })
  })

  it('ne montre jamais l’adresse précise à un visiteur, ni le formulaire de visite au propriétaire', async () => {
    signedIn(member, { 'GET /housing/properties/p1/': { status: 200, data: property({ is_mine: true, address_details: 'Rue 123' }) } })
    renderApp('/logements/p1')
    expect(await screen.findByText(/Adresse précise \(visible de vous seul\) : Rue 123/, undefined, LAZY)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Envoyer ma demande de visite' })).not.toBeInTheDocument()
  })

  it('n’affiche l’adresse qu’après l’acceptation de la visite', async () => {
    const visit = (overrides: Partial<Visit>): Visit => ({
      id: 'v1', property: 'p1', property_title: 'Maison de 3 chambres à Agoè', property_owner: 'Kossi Bailleur', visitor_name: 'Ama', scheduled_at: '2030-05-12T10:00:00Z',
      message: '', status: 'PENDING', status_label: 'En attente', owner_note: '', address_details: '', decided_at: null, created_at: '2026-11-10T08:00:00Z', ...overrides,
    })
    signedIn(member, {
      'GET /housing/visits/': { status: 200, data: page([visit({}), visit({ id: 'v2', status: 'ACCEPTED', status_label: 'Acceptée', address_details: 'Rue 123, derrière la pharmacie' })]) },
    })
    renderApp('/mes-visites')
    expect(await screen.findByText('Adresse du logement : Rue 123, derrière la pharmacie', undefined, LAZY)).toBeInTheDocument()
    expect(screen.getAllByText(/Adresse du logement/)).toHaveLength(1)
  })
})

describe('Aide à domicile', () => {
  it('formate le numéro pour qu’il soit lisible', () => {
    expect(prettyPhone('+22890123456')).toBe('+228 90 12 34 56')
    expect(prettyPhone('+33612345678')).toBe('+33612345678')
  })

  it('un visiteur non connecté voit la fiche mais pas le numéro', async () => {
    fakeApi({
      '/locations/regions/': { status: 200, data: [] },
      '/domestic/services/': { status: 200, data: [{ code: 'HOUSEKEEPING', label: 'Ménage et entretien' }] },
      'GET /domestic/offers/': { status: 200, data: page([offer()]) },
    })
    renderApp('/domestiques')
    expect(await screen.findByText('Ama, ménagère expérimentée', undefined, LAZY)).toBeInTheDocument()
    expect(screen.getByText('+228 •• •• 56')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Se connecter pour voir le numéro' })).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Appeler' })).not.toBeInTheDocument()
    expect(screen.getByText(/ne payez jamais à l’avance/)).toBeInTheDocument()
  })

  it('un membre vérifié peut appeler et écrire sur WhatsApp', async () => {
    signedIn(member, {
      '/domestic/services/': { status: 200, data: [] },
      'GET /domestic/offers/': { status: 200, data: page([offer({ contact_phone: '+22890123456', phone_visible: true })]) },
    })
    renderApp('/domestiques')
    expect(await screen.findByText('+228 90 12 34 56', undefined, LAZY)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Appeler/ })).toHaveAttribute('href', 'tel:+22890123456')
    expect(screen.getByRole('link', { name: /WhatsApp/ })).toHaveAttribute('href', 'https://wa.me/22890123456')
  })

  it('exige le consentement avant de publier le numéro', async () => {
    const draft = offer({ status: 'DRAFT', status_label: 'Brouillon', contact_phone: '+22890123456', phone_visible: true, is_mine: true })
    signedIn(member, {
      '/domestic/services/': { status: 200, data: [{ code: 'HOUSEKEEPING', label: 'Ménage et entretien' }] },
      'GET /domestic/offers/mine/': { status: 200, data: draft },
      'POST /domestic/offers/mine/publish/': { status: 200, data: { ...draft, status: 'PUBLISHED', status_label: 'Publiée' } },
    })
    const user = userEvent.setup()
    renderApp('/mes-offres-domestiques')
    const publish = await screen.findByRole('button', { name: 'Publier ma fiche' }, LAZY)
    expect(publish).toBeDisabled()
    await user.click(screen.getByRole('checkbox', { name: /J’accepte que mon numéro/ }))
    expect(publish).toBeEnabled()
    await user.click(publish)
    await waitFor(() => {
      expect(requests.find((r) => r.method === 'POST' && r.url === '/domestic/offers/mine/publish/')?.data).toEqual({ consent: true })
    })
  })
})
