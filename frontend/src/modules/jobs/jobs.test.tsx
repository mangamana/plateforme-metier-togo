import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { makeUser, session, withExistingSession } from '../../test/authFixtures'
import { fakeApi, requests } from '../../test/fakeApi'
import {
  INTERVIEW_ID, JOB_APPLICATION_ID, OFFER_ID, makeInterview, makeJobApplication, makeManagedOffer, makeOfferCard,
  makeOfferDetail, makeRecruiterApplication,
} from '../../test/jobsFixtures'
import { renderApp } from '../../test/renderApp'
import { page } from '../../test/servicesFixtures'
import type { CurrentUser } from '../../types/auth'

const LAZY = { timeout: 10_000 }
const CATEGORIES = [{ id: 1, name: 'Construction', slug: 'construction', description: '', icon: '', profession_count: 3 }]
const recruiterUser = makeUser({
  roles: [
    { code: 'CLIENT', name: 'Client', assignment_policy: 'SELF_SERVICE', granted_at: '2026-10-31T08:00:00Z' },
    { code: 'RECRUITER', name: 'Entreprise / recruteur', assignment_policy: 'REQUIRES_APPROVAL', granted_at: '2026-10-31T08:00:00Z' },
  ],
})

function signedIn(user: CurrentUser, routes: Parameters<typeof fakeApi>[0] = {}) {
  withExistingSession()
  fakeApi({
    'POST /auth/refresh/': { status: 200, data: session(user) },
    '/professions/categories/': { status: 200, data: CATEGORIES },
    '/locations/regions/': { status: 200, data: [] },
    '/messages/unread-count/': { status: 404 },
    '/notifications/unread-count/': { status: 404 },
    ...routes,
  })
}

describe('Catalogues emplois et missions', () => {
  it('affiche les offres renvoyées par l’API, sans donnée statique', async () => {
    fakeApi({
      '/professions/categories/': { status: 200, data: CATEGORIES },
      'GET /jobs/': { status: 200, data: page([makeOfferCard(), makeOfferCard({ id: 'b', title: 'Stage en gestion', opportunity_type: 'INTERNSHIP', type_label: 'Stage', notice: 'Un stage s’inscrit dans un cadre de formation.' })]) },
    })
    renderApp('/emplois')
    expect(await screen.findByRole('heading', { level: 1, name: 'Offres d’emploi' }, LAZY)).toBeInTheDocument()
    expect(await screen.findByText('Menuisier qualifié pour atelier')).toBeInTheDocument()
    expect(screen.getAllByText('80 000 – 120 000 FCFA par mois').length).toBe(2)
    expect(screen.getByText('Un stage s’inscrit dans un cadre de formation.')).toBeInTheDocument() // stage distingué d'un emploi
    expect(screen.getByRole('link', { name: 'Menuisier qualifié pour atelier' })).toHaveAttribute('href', `/emplois/${OFFER_ID}`)
    expect(screen.queryByText('Bientôt disponible')).not.toBeInTheDocument()
  })

  it('transmet les filtres combinés au serveur', async () => {
    fakeApi({ '/professions/categories/': { status: 200, data: CATEGORIES }, 'GET /jobs/': { status: 200, data: page([]) } })
    const user = userEvent.setup()
    renderApp('/emplois')
    await user.click(await screen.findByRole('button', { name: /Filtres/ }, LAZY))
    await user.selectOptions(screen.getByLabelText('Type'), 'PERMANENT')
    await user.click(screen.getByRole('checkbox', { name: 'Travail à distance' }))
    await waitFor(() => {
      const last = [...requests].reverse().find((r) => r.url === '/jobs/')
      expect(last?.params).toMatchObject({ opportunity_type: 'PERMANENT', remote: 'true' })
    })
    const last = [...requests].reverse().find((r) => r.url === '/jobs/')
    expect(last?.params).not.toHaveProperty('experience')
    expect(await screen.findByText('Aucune opportunité ne correspond')).toBeInTheDocument()
  })

  it('signale les besoins urgents sans changer l’ordre des résultats', async () => {
    fakeApi({
      '/professions/categories/': { status: 200, data: CATEGORIES },
      'GET /missions/': {
        status: 200,
        data: page([
          makeOfferCard({ id: 'm1', kind: 'MISSION', title: 'Mission calme', opportunity_type: 'DAILY_MISSION', type_label: 'Mission à la journée' }),
          makeOfferCard({ id: 'm2', kind: 'MISSION', title: 'Mission urgente', is_urgent: true, opportunity_type: 'DAILY_MISSION', type_label: 'Mission à la journée' }),
        ]),
      },
    })
    renderApp('/missions')
    expect(await screen.findByText('Besoin urgent', {}, LAZY)).toBeInTheDocument()
    const titles = screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent).filter((t) => t?.startsWith('Mission'))
    expect(titles).toEqual(['Mission calme', 'Mission urgente']) // l'ordre vient du serveur : aucun tri artificiel
  })

  it('signale une erreur de chargement avec un bouton Réessayer', async () => {
    fakeApi({ '/professions/categories/': { status: 200, data: [] }, 'GET /jobs/': { status: 500, data: { code: 'server_error', message: 'Erreur serveur.' } } })
    renderApp('/emplois')
    expect(await screen.findByRole('alert', {}, LAZY)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Réessayer' })).toBeInTheDocument()
  })
})

describe('Détail et candidature', () => {
  const detail = (extra = {}) => ({ [`GET /jobs/${OFFER_ID}/`]: { status: 200, data: makeOfferDetail(extra) } })

  it('invite un visiteur à se connecter', async () => {
    fakeApi(detail())
    renderApp(`/emplois/${OFFER_ID}`)
    expect(await screen.findByRole('heading', { level: 1, name: 'Menuisier qualifié pour atelier' }, LAZY)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Se connecter pour postuler' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Envoyer ma candidature' })).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Atelier Kara Bois' })).toHaveAttribute('href', '/recruteurs/atelier-kara-bois')
  })

  it('envoie une candidature avec un message', async () => {
    signedIn(makeUser(), { ...detail(), [`POST /jobs/${OFFER_ID}/applications/`]: { status: 201, data: makeJobApplication() } })
    const user = userEvent.setup()
    renderApp(`/emplois/${OFFER_ID}`)
    await user.type(await screen.findByLabelText(/Message de motivation/, {}, LAZY), 'Je suis menuisier depuis 5 ans.')
    await user.click(screen.getByRole('button', { name: 'Envoyer ma candidature' }))
    await waitFor(() => expect(requests.some((r) => r.method === 'POST' && r.url.endsWith('/applications/'))).toBe(true))
    expect(requests.find((r) => r.url.endsWith('/applications/'))?.data).toEqual({ message: 'Je suis menuisier depuis 5 ans.' })
  })

  it('affiche l’erreur du serveur en cas de doublon', async () => {
    signedIn(makeUser(), {
      ...detail(),
      [`POST /jobs/${OFFER_ID}/applications/`]: { status: 409, data: { code: 'application_exists', message: 'Vous avez déjà postulé à cette offre.' } },
    })
    const user = userEvent.setup()
    renderApp(`/emplois/${OFFER_ID}`)
    await user.click(await screen.findByRole('button', { name: 'Envoyer ma candidature' }, LAZY))
    expect(await screen.findByText('Vous avez déjà postulé à cette offre.')).toBeInTheDocument()
  })

  it('bloque la candidature à une offre pourvue ou déjà envoyée', async () => {
    signedIn(makeUser(), detail({ status: 'FILLED', apply_blocked_reason: 'Cette offre est pourvue.' }))
    renderApp(`/emplois/${OFFER_ID}`)
    expect(await screen.findByText('Cette offre est pourvue.', {}, LAZY)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Envoyer ma candidature' })).not.toBeInTheDocument()
  })

  it('montre le statut d’une candidature existante', async () => {
    signedIn(makeUser(), detail({ my_application: { id: JOB_APPLICATION_ID, status: 'SHORTLISTED' } }))
    renderApp(`/emplois/${OFFER_ID}`)
    expect(await screen.findByText('Présélectionnée', {}, LAZY)).toBeInTheDocument()
  })

  it('n’affiche l’adresse précise d’une mission qu’au candidat accepté', async () => {
    signedIn(makeUser(), {
      [`GET /missions/${OFFER_ID}/`]: undefined as never,
      [`GET /jobs/${OFFER_ID}/`]: { status: 200, data: makeOfferDetail({ kind: 'MISSION', address_details: 'Rue 14, maison bleue', my_application: { id: 'x', status: 'ACCEPTED' } }) },
    })
    renderApp(`/missions/${OFFER_ID}`)
    expect(await screen.findByText('Adresse précise : Rue 14, maison bleue', {}, LAZY)).toBeInTheDocument()
  })
})

describe('Espace candidat', () => {
  it('redirige un visiteur vers la connexion', async () => {
    fakeApi({})
    const { router } = renderApp('/espace-candidat/candidatures')
    expect(await screen.findByRole('heading', { level: 1, name: 'Connexion' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/connexion')
  })

  it('liste les candidatures et retire une candidature après confirmation', async () => {
    let withdrawn = false
    signedIn(makeUser(), {
      'GET /job-applications/': { status: 200, data: page([makeJobApplication()]) },
      [`POST /job-applications/${JOB_APPLICATION_ID}/withdraw/`]: () => {
        withdrawn = true
        return { status: 200, data: makeRecruiterApplication({ status: 'WITHDRAWN' }) }
      },
    })
    const user = userEvent.setup()
    renderApp('/espace-candidat/candidatures')
    expect(await screen.findByText('Menuisier qualifié pour atelier', {}, LAZY)).toBeInTheDocument()
    expect(screen.getAllByText('Envoyée').length).toBeGreaterThan(1) // badge + option du filtre
    await user.click(screen.getByRole('button', { name: 'Retirer ma candidature' }))
    expect(withdrawn).toBe(false)
    await user.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Retirer' }))
    await waitFor(() => expect(withdrawn).toBe(true))
  })

  it('répond à un entretien : acceptation et demande de modification motivée', async () => {
    const bodies: unknown[] = []
    signedIn(makeUser(), {
      'GET /interviews/': { status: 200, data: page([makeInterview()]) },
      [`POST /interviews/${INTERVIEW_ID}/respond/`]: (request) => {
        bodies.push(request.data)
        return { status: 200, data: makeInterview({ status: 'ACCEPTED', allowed_actions: [] }) }
      },
    })
    const user = userEvent.setup()
    renderApp('/espace-candidat/entretiens')
    expect(await screen.findByText(/Venez avec vos réalisations/, {}, LAZY)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Demander une modification' }))
    const dialog = await screen.findByRole('dialog')
    await user.type(within(dialog).getByLabelText(/Que souhaitez-vous modifier/), 'Plutôt mardi après-midi.')
    await user.click(within(dialog).getByRole('button', { name: 'Envoyer' }))
    await waitFor(() => expect(bodies).toEqual([{ action: 'change', message: 'Plutôt mardi après-midi.' }]))
  })

  it('gère la disponibilité, avec une date obligatoire pour « à partir d’une date »', async () => {
    let body: unknown = null
    signedIn(makeUser(), {
      'GET /availability/': { status: 200, data: { availability_status: 'AVAILABLE', availability_message: '', available_from: null } },
      'PUT /availability/': (request) => {
        body = request.data
        return { status: 200, data: {} }
      },
    })
    const user = userEvent.setup()
    renderApp('/espace-candidat/disponibilite')
    await user.selectOptions(await screen.findByLabelText('Mon statut', {}, LAZY), 'FROM_DATE')
    await user.type(await screen.findByLabelText('Disponible à partir du'), '2027-01-15')
    await user.click(screen.getByRole('button', { name: 'Enregistrer' }))
    await waitFor(() => expect(body).toEqual({ availability_status: 'FROM_DATE', availability_message: '', available_from: '2027-01-15' }))
    expect(await screen.findByText('Disponibilité enregistrée.')).toBeInTheDocument()
  })

  it('invite à créer un profil professionnel quand il n’existe pas', async () => {
    signedIn(makeUser(), { 'GET /availability/': { status: 404, data: { code: 'profile_not_found', message: 'Aucun profil.' } } })
    renderApp('/espace-candidat/disponibilite')
    expect(await screen.findByText(/créez d’abord votre profil professionnel/, {}, LAZY)).toBeInTheDocument()
  })
})

describe('Espace recruteur', () => {
  it('affiche les statistiques réelles et les offres', async () => {
    signedIn(recruiterUser, {
      '/jobs/mine/stats/': { status: 200, data: { published_offers: 2, total_offers: 3, applications: 9, pending_applications: 4, shortlisted: 2, accepted: 1, upcoming_interviews: 3, filled_offers: 1 } },
      'GET /jobs/mine/': { status: 200, data: page([makeManagedOffer()]) },
    })
    renderApp('/espace-recruteur')
    expect(await screen.findByText('Offres publiées', {}, LAZY)).toBeInTheDocument()
    const stat = (label: string) => screen.getByText(label).previousElementSibling?.textContent
    expect(stat('Offres publiées')).toBe('2')
    expect(stat('Candidatures reçues')).toBe('9')
    expect(stat('Entretiens à venir')).toBe('3')
    expect(await screen.findByText('3 candidature(s) · 2 à examiner')).toBeInTheDocument()
  })

  it('valide le formulaire d’offre avant tout envoi puis crée un brouillon', async () => {
    signedIn(recruiterUser, {
      'POST /jobs/': { status: 201, data: makeManagedOffer({ status: 'DRAFT', allowed_actions: ['edit', 'publish'] }) },
      [`GET /jobs/${OFFER_ID}/`]: { status: 200, data: makeManagedOffer({ status: 'DRAFT', allowed_actions: ['edit', 'publish'] }) },
      [`GET /jobs/${OFFER_ID}/applications/`]: { status: 200, data: [] },
    })
    const user = userEvent.setup()
    const { router } = renderApp('/espace-recruteur/offres/nouvelle')
    await user.click(await screen.findByRole('button', { name: 'Enregistrer le brouillon' }, LAZY))
    expect(await screen.findByText('Le titre doit comporter au moins 5 caractères.')).toBeInTheDocument()
    expect(screen.getByText('Choisissez une catégorie.')).toBeInTheDocument()
    expect(requests.some((r) => r.method === 'POST' && r.url === '/jobs/')).toBe(false)

    await user.type(screen.getByLabelText('Titre'), 'Menuisier qualifié pour atelier')
    await user.selectOptions(await screen.findByLabelText('Catégorie professionnelle'), '1')
    await user.click(screen.getByRole('button', { name: 'Enregistrer le brouillon' }))
    await waitFor(() => expect(router.state.location.pathname).toBe(`/espace-recruteur/offres/${OFFER_ID}`))
    expect(requests.find((r) => r.method === 'POST' && r.url === '/jobs/')?.data).toMatchObject({
      opportunity_type: 'PERMANENT', title: 'Menuisier qualifié pour atelier', category: 1, positions: 1, is_urgent: false,
    })
  })

  it('une mission est publiée sur la rubrique des missions', async () => {
    signedIn(makeUser(), {
      'POST /missions/': { status: 201, data: makeManagedOffer({ kind: 'MISSION', status: 'DRAFT' }) },
      [`GET /jobs/${OFFER_ID}/`]: { status: 200, data: makeManagedOffer({ kind: 'MISSION', status: 'DRAFT', allowed_actions: ['edit', 'publish'] }) },
      [`GET /jobs/${OFFER_ID}/applications/`]: { status: 200, data: [] },
    })
    const user = userEvent.setup()
    renderApp('/espace-recruteur/offres/nouvelle?famille=mission')
    await user.type(await screen.findByLabelText('Titre', {}, LAZY), 'Électricien pour une journée')
    await user.selectOptions(await screen.findByLabelText('Catégorie professionnelle'), '1')
    await user.click(screen.getByRole('checkbox', { name: /Besoin urgent/ }))
    await user.click(screen.getByRole('button', { name: 'Enregistrer le brouillon' }))
    await waitFor(() => expect(requests.some((r) => r.method === 'POST' && r.url === '/missions/')).toBe(true))
    expect(requests.find((r) => r.url === '/missions/' && r.method === 'POST')?.data).toMatchObject({ opportunity_type: 'TEMPORARY_MISSION', is_urgent: true })
  })

  it('liste ce qui manque avant publication', async () => {
    signedIn(recruiterUser, {
      [`GET /jobs/${OFFER_ID}/`]: { status: 200, data: makeManagedOffer({ status: 'DRAFT', allowed_actions: ['edit', 'publish', 'delete'], publication_errors: { description: ['Décrivez l’offre (50 caractères minimum).'], location: ['Indiquez le lieu (localité).'] } }) },
      [`GET /jobs/${OFFER_ID}/applications/`]: { status: 200, data: [] },
    })
    renderApp(`/espace-recruteur/offres/${OFFER_ID}`)
    expect(await screen.findByText('Décrivez l’offre (50 caractères minimum).', {}, LAZY)).toBeInTheDocument()
    expect(screen.getByText('Indiquez le lieu (localité).')).toBeInTheDocument()
  })

  it('traite une candidature : présélection puis erreur « postes pourvus » du serveur', async () => {
    signedIn(recruiterUser, {
      [`GET /jobs/${OFFER_ID}/`]: { status: 200, data: makeManagedOffer() },
      [`GET /jobs/${OFFER_ID}/applications/`]: { status: 200, data: [makeRecruiterApplication()] },
      [`POST /job-applications/${JOB_APPLICATION_ID}/accept/`]: { status: 409, data: { code: 'positions_filled', message: 'Tous les postes sont pourvus.' } },
    })
    const user = userEvent.setup()
    renderApp(`/espace-recruteur/offres/${OFFER_ID}`)
    expect(await screen.findByText('Kodjo Candidat', {}, LAZY)).toBeInTheDocument()
    expect(screen.getByText(/Je suis menuisier depuis 5 ans/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Voir le profil, le portfolio et les avis/ })).toHaveAttribute('href', '/professionnels/kodjo-menuisier')
    await user.click(screen.getByRole('button', { name: 'Accepter' }))
    expect(await screen.findByText('Tous les postes sont pourvus.')).toBeInTheDocument()
  })

  it('propose un entretien avec date, heure et lieu', async () => {
    signedIn(recruiterUser, {
      [`GET /jobs/${OFFER_ID}/`]: { status: 200, data: makeManagedOffer() },
      [`GET /jobs/${OFFER_ID}/applications/`]: { status: 200, data: [makeRecruiterApplication()] },
      'POST /interviews/': { status: 201, data: makeInterview() },
    })
    const user = userEvent.setup()
    renderApp(`/espace-recruteur/offres/${OFFER_ID}`)
    await user.click(await screen.findByRole('button', { name: 'Proposer un entretien' }, LAZY))
    const dialog = await screen.findByRole('dialog')
    await user.type(within(dialog).getByLabelText('Date'), '2027-03-10')
    await user.type(within(dialog).getByLabelText('Heure'), '09:30')
    await user.type(within(dialog).getByLabelText('Lieu'), 'Atelier, Kara')
    await user.click(within(dialog).getByRole('button', { name: 'Envoyer la proposition' }))
    await waitFor(() => expect(requests.some((r) => r.method === 'POST' && r.url === '/interviews/')).toBe(true))
    expect(requests.find((r) => r.url === '/interviews/' && r.method === 'POST')?.data).toMatchObject({ application: JOB_APPLICATION_ID, mode: 'IN_PERSON', location_or_link: 'Atelier, Kara' })
  })

  it('recherche des professionnels selon leur disponibilité', async () => {
    signedIn(recruiterUser, {
      'GET /availability/professionals/': {
        status: 200,
        data: page([{ slug: 'ama-couture', name: 'Ama M.', title: 'Couturière', profession: 'Couturier', location: 'Maritime', availability: { status: 'PART_TIME', label: 'Disponible à temps partiel', available_from: null, message: '' }, reputation: { average: null, count: 0, completed_jobs: 0, criteria: { quality: null, timeliness: null, communication: null, professionalism: null } } }]),
      },
    })
    const user = userEvent.setup()
    renderApp('/espace-recruteur/professionnels')
    expect(await screen.findByText('Disponible à temps partiel', {}, LAZY)).toBeInTheDocument()
    await user.click(screen.getByRole('checkbox', { name: 'Disponible à temps partiel' }))
    await waitFor(() => {
      const last = [...requests].reverse().find((r) => r.url === '/availability/professionals/')
      expect(last?.params).toMatchObject({ availability: 'AVAILABLE,PART_TIME' })
    })
  })

  it('affiche le profil public d’un recruteur sans donnée privée', async () => {
    fakeApi({
      '/recruiters/atelier-kara-bois/': {
        status: 200,
        data: { recruiter: { slug: 'atelier-kara-bois', organization_name: 'Atelier Kara Bois', type_label: 'Entreprise', description: 'Menuiserie à Kara.', logo: null, website: '', location_label: 'Kara', verified: false }, offers: [makeOfferCard()] },
      },
    })
    renderApp('/recruteurs/atelier-kara-bois')
    expect(await screen.findByRole('heading', { level: 1, name: 'Atelier Kara Bois' }, LAZY)).toBeInTheDocument()
    expect(screen.getByText(/pas encore été vérifiée/)).toBeInTheDocument()
    expect(screen.getByText('Menuisier qualifié pour atelier')).toBeInTheDocument()
    expect(document.body.textContent).not.toMatch(/\+228/)
  })
})
