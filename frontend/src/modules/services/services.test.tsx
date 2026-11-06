import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { makeUser, session, withExistingSession } from '../../test/authFixtures'
import { fakeApi, requests } from '../../test/fakeApi'
import { professionalUser } from '../../test/profileFixtures'
import { renderApp } from '../../test/renderApp'
import { makeClientRequest, makeProRequest, makeProposal, noReputation, page } from '../../test/servicesFixtures'
import type { CurrentUser } from '../../types/auth'

const LAZY = { timeout: 10_000 }
const REQUEST_ID = '11111111-1111-4111-8111-111111111111'
const CATEGORIES = [{ id: 1, name: 'Textile et mode', slug: 'textile', description: '', icon: '', profession_count: 3 }]

function signedIn(user: CurrentUser, routes: Parameters<typeof fakeApi>[0] = {}) {
  withExistingSession()
  fakeApi({
    'POST /auth/refresh/': { status: 200, data: session(user) },
    '/professions/categories/': { status: 200, data: CATEGORIES },
    '/locations/regions/': { status: 200, data: [] },
    '/unread-count/': { status: 404 },
    ...routes,
  })
}

describe('Accès aux demandes', () => {
  it('redirige un visiteur vers la connexion', async () => {
    fakeApi({})
    const { router } = renderApp('/mes-demandes')
    expect(await screen.findByRole('heading', { level: 1, name: 'Connexion' }, { timeout: 10_000 })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/connexion')
  })

  it('un visiteur ne peut pas publier : la création de demande exige la connexion', async () => {
    fakeApi({})
    const { router } = renderApp('/mes-demandes/nouvelle')
    expect(await screen.findByRole('heading', { level: 1, name: 'Connexion' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/connexion')
    expect(requests.some((r) => r.method === 'POST' && r.url.startsWith('/service-requests'))).toBe(false)
  })

  it('explique comment obtenir le rôle requis sans appeler l’API', async () => {
    signedIn(makeUser({ roles: [] }))
    renderApp('/mes-demandes')
    expect(await screen.findByText(/nécessite le rôle « Client »/, {}, LAZY)).toBeInTheDocument()
    expect(requests.some((r) => r.url.startsWith('/service-requests'))).toBe(false)
  })
})

describe('Espace client — demandes', () => {
  it('liste mes demandes avec leur statut et le nombre de propositions', async () => {
    signedIn(makeUser(), {
      'GET /service-requests/': {
        status: 200,
        data: page([makeClientRequest({ proposals_count: 3 }), makeClientRequest({ id: 'b', title: 'Mur de clôture', status: 'DRAFT', status_label: 'Brouillon' })]),
      },
    })
    renderApp('/mes-demandes')
    expect(await screen.findByRole('heading', { level: 1, name: 'Mes demandes' }, LAZY)).toBeInTheDocument()
    expect(await screen.findByText('Robe de cérémonie sur mesure')).toBeInTheDocument()
    expect(screen.getByText('3 propositions')).toBeInTheDocument()
    expect(screen.getAllByText('Brouillon').length).toBeGreaterThan(1) // badge de la carte + option du filtre
  })

  it('affiche un état vide explicite', async () => {
    signedIn(makeUser(), { 'GET /service-requests/': { status: 200, data: page([]) } })
    renderApp('/mes-demandes')
    expect(await screen.findByText('Vous n’avez pas encore de demande', {}, LAZY)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Décrire mon besoin' })).toHaveAttribute('href', '/mes-demandes/nouvelle')
  })

  it('valide le formulaire de création avant tout envoi', async () => {
    signedIn(makeUser())
    const user = userEvent.setup()
    renderApp('/mes-demandes/nouvelle')

    await user.click(await screen.findByRole('button', { name: 'Enregistrer en brouillon' }, LAZY))
    expect(await screen.findByText('Le titre doit comporter au moins 5 caractères.')).toBeInTheDocument()
    expect(screen.getByText('Décrivez votre besoin (10 caractères minimum).')).toBeInTheDocument()
    expect(screen.getByText('Choisissez une catégorie.')).toBeInTheDocument()
    expect(requests.some((r) => r.method === 'POST' && r.url.startsWith('/service-requests'))).toBe(false)
  })

  it('refuse un budget maximum inférieur au minimum', async () => {
    signedIn(makeUser())
    const user = userEvent.setup()
    renderApp('/mes-demandes/nouvelle')
    await user.type(await screen.findByLabelText('Budget minimum (FCFA) (facultatif)', {}, LAZY), '50000')
    await user.type(screen.getByLabelText('Budget maximum (FCFA) (facultatif)'), '10000')
    await user.click(screen.getByRole('button', { name: 'Enregistrer en brouillon' }))
    expect(await screen.findByText('Le budget maximum doit être supérieur au minimum.')).toBeInTheDocument()
  })

  it('crée puis publie une demande valide', async () => {
    signedIn(makeUser(), {
      'POST /service-requests/': { status: 201, data: makeClientRequest({ status: 'DRAFT', allowed_actions: ['edit', 'publish'] }) },
      [`POST /service-requests/${REQUEST_ID}/publish/`]: { status: 200, data: makeClientRequest() },
      [`GET /service-requests/${REQUEST_ID}/`]: { status: 200, data: makeClientRequest() },
      [`GET /service-requests/${REQUEST_ID}/events/`]: { status: 200, data: [] },
      'GET /proposals/': { status: 200, data: page([]) },
    })
    const user = userEvent.setup()
    const { router } = renderApp('/mes-demandes/nouvelle')

    await user.type(await screen.findByLabelText('Titre de la demande', {}, LAZY), 'Robe de cérémonie sur mesure')
    await user.type(screen.getByLabelText('Description du besoin'), 'Je souhaite une robe en wax pour un mariage.')
    await user.selectOptions(await screen.findByLabelText('Catégorie'), '1')
    await user.type(screen.getByLabelText('Budget minimum (FCFA) (facultatif)'), '20000')
    await user.click(screen.getByRole('button', { name: 'Publier ma demande' }))

    await waitFor(() => expect(router.state.location.pathname).toBe(`/mes-demandes/${REQUEST_ID}`))
    const create = requests.find((r) => r.method === 'POST' && r.url === '/service-requests/')
    expect(create?.data).toMatchObject({
      title: 'Robe de cérémonie sur mesure',
      category: 1,
      budget_min: 20000,
      budget_max: null,
      urgency: 'NORMAL',
    })
    expect(requests.some((r) => r.method === 'POST' && r.url.endsWith('/publish/'))).toBe(true)
  })
})

describe('Propositions — côté client', () => {
  const detail = makeClientRequest({ proposals_count: 2 })
  const cheap = makeProposal({ id: 'p-cheap', amount: 30000, professional: { ...makeProposal().professional, name: 'Koffi T.' } })
  const rated = makeProposal({ id: 'p-rated', amount: 45000 })

  it('compare les propositions et accepte après confirmation', async () => {
    let accepted = false
    signedIn(makeUser(), {
      [`GET /service-requests/${REQUEST_ID}/`]: { status: 200, data: detail },
      [`GET /service-requests/${REQUEST_ID}/events/`]: { status: 200, data: [] },
      'GET /proposals/': { status: 200, data: page([cheap, rated]) },
      'POST /proposals/p-rated/accept/': () => {
        accepted = true
        return { status: 200, data: { ...rated, status: 'ACCEPTED', allowed_actions: [] } }
      },
    })
    const user = userEvent.setup()
    renderApp(`/mes-demandes/${REQUEST_ID}`)

    const table = await screen.findByRole('table', { name: 'Comparaison des propositions reçues' }, LAZY)
    const rows = within(table).getAllByRole('row')
    expect(within(rows[1]).getByText('Koffi T.')).toBeInTheDocument() // tri par prix croissant
    expect(within(rows[1]).getByText('le moins cher')).toBeInTheDocument()
    expect(within(rows[1]).getByText('4,5')).toBeInTheDocument()

    const cards = screen.getAllByRole('listitem').filter((li) => within(li).queryByRole('button', { name: 'Accepter' }))
    await user.click(within(cards[1]).getByRole('button', { name: 'Accepter' }))
    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getByText(/ne gère aucun paiement/)).toBeInTheDocument()
    expect(accepted).toBe(false) // rien n'est envoyé avant la confirmation
    await user.click(within(dialog).getByRole('button', { name: 'Accepter la proposition' }))
    await waitFor(() => expect(accepted).toBe(true))
    expect(await screen.findByText(/Proposition acceptée : les autres propositions ont été clôturées/)).toBeInTheDocument()
  })

  it('affiche l’erreur du serveur quand l’acceptation est refusée', async () => {
    signedIn(makeUser(), {
      [`GET /service-requests/${REQUEST_ID}/`]: { status: 200, data: detail },
      [`GET /service-requests/${REQUEST_ID}/events/`]: { status: 200, data: [] },
      'GET /proposals/': { status: 200, data: page([rated]) },
      'POST /proposals/p-rated/accept/': {
        status: 400,
        data: { code: 'invalid_transition', message: 'Un prestataire a déjà été sélectionné.' },
      },
    })
    const user = userEvent.setup()
    renderApp(`/mes-demandes/${REQUEST_ID}`)
    await user.click(await screen.findByRole('button', { name: 'Accepter' }, LAZY))
    await user.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Accepter la proposition' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Un prestataire a déjà été sélectionné.')
  })
})

describe('Espace professionnel — demandes et propositions', () => {
  it('liste les demandes disponibles, filtre côté serveur et ne montre aucune donnée privée du client', async () => {
    signedIn(professionalUser, {
      'GET /service-requests/available/': { status: 200, data: page([makeProRequest()]) },
    })
    const user = userEvent.setup()
    renderApp('/demandes')
    expect(await screen.findByText('Robe de cérémonie sur mesure', {}, LAZY)).toBeInTheDocument()
    expect(document.body.textContent).not.toMatch(/\+228|90123456/)

    await user.selectOptions(screen.getByLabelText('Urgence'), 'URGENT')
    await waitFor(() => {
      const last = [...requests].reverse().find((r) => r.url === '/service-requests/available/')
      expect(last?.params).toMatchObject({ urgency: 'URGENT' })
    })
    // Les paramètres vides ne sont pas envoyés.
    const last = [...requests].reverse().find((r) => r.url === '/service-requests/available/')
    expect(last?.params).not.toHaveProperty('region')
  })

  it('valide puis envoie une proposition', async () => {
    signedIn(professionalUser, {
      [`GET /service-requests/${REQUEST_ID}/`]: { status: 200, data: makeProRequest() },
      'POST /proposals/': { status: 201, data: makeProposal({ allowed_actions: ['edit', 'withdraw'] }) },
    })
    const user = userEvent.setup()
    renderApp(`/demandes/${REQUEST_ID}`)

    await user.click(await screen.findByRole('button', { name: 'Envoyer la proposition' }, LAZY))
    expect(await screen.findByText('Décrivez votre solution (10 caractères minimum).')).toBeInTheDocument()
    expect(screen.getByText('Saisissez un montant en FCFA supérieur à 0, en chiffres.')).toBeInTheDocument()
    expect(requests.some((r) => r.method === 'POST' && r.url === '/proposals/')).toBe(false)

    await user.type(screen.getByLabelText('Description de votre solution'), 'Je réalise la robe en 10 jours avec tissu fourni.')
    await user.type(screen.getByLabelText('Montant proposé (FCFA)'), '35000')
    await user.type(screen.getByLabelText('Délai de réalisation (jours)'), '10')
    await user.click(screen.getByRole('button', { name: 'Envoyer la proposition' }))

    await waitFor(() => expect(requests.some((r) => r.method === 'POST' && r.url === '/proposals/')).toBe(true))
    const post = requests.find((r) => r.method === 'POST' && r.url === '/proposals/')
    expect(post?.data).toMatchObject({ request: REQUEST_ID, amount: 35000, delay_days: 10, conditions: '' })
  })

  it('n’affiche pas le formulaire quand une proposition active existe', async () => {
    signedIn(professionalUser, {
      [`GET /service-requests/${REQUEST_ID}/`]: {
        status: 200,
        data: makeProRequest({ my_proposal: { id: 'p1', status: 'PENDING', amount: 35000 }, allowed_actions: ['send_proposal'] }),
      },
    })
    renderApp(`/demandes/${REQUEST_ID}`)
    expect(await screen.findByText('Votre proposition : 35 000 FCFA', {}, LAZY)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Envoyer la proposition' })).not.toBeInTheDocument()
  })

  it('montre l’adresse précise seulement au prestataire retenu', async () => {
    signedIn(professionalUser, {
      [`GET /service-requests/${REQUEST_ID}/`]: {
        status: 200,
        data: makeProRequest({
          status: 'PROVIDER_SELECTED',
          is_selected_provider: true,
          address_details: 'Rue 12, Agoè',
          agreed_amount: 35000,
          allowed_actions: ['start'],
        }),
      },
    })
    renderApp(`/demandes/${REQUEST_ID}`)
    expect(await screen.findByText('Adresse précise : Rue 12, Agoè', {}, LAZY)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Démarrer la prestation' })).toBeInTheDocument()
  })

  it('suit mes propositions envoyées', async () => {
    signedIn(professionalUser, {
      'GET /proposals/': { status: 200, data: page([makeProposal({ status: 'REJECTED', status_label: 'Refusée', allowed_actions: [] })]) },
    })
    renderApp('/mes-propositions')
    expect(await screen.findByText('Refusée', {}, LAZY)).toBeInTheDocument()
    const call = requests.find((r) => r.url === '/proposals/')
    expect(call?.params).toMatchObject({ scope: 'sent' })
  })
})

describe('Avis après prestation', () => {
  const completed = makeClientRequest({
    status: 'COMPLETED',
    status_label: 'Terminée',
    can_review: true,
    allowed_actions: [],
    provider: { id: 'p1', slug: 'akouvi-couture', name: 'Akouvi K.', title: 'Couturière', photo: null, reputation: noReputation },
    agreed_amount: 35000,
  })

  function completedRoutes(extra: Parameters<typeof fakeApi>[0] = {}) {
    return {
      [`GET /service-requests/${REQUEST_ID}/`]: { status: 200, data: completed },
      [`GET /service-requests/${REQUEST_ID}/events/`]: { status: 200, data: [] },
      'GET /proposals/': { status: 200, data: page([]) },
      ...extra,
    }
  }

  it('exige une note pour chaque critère puis publie l’avis', async () => {
    signedIn(makeUser(), completedRoutes({ 'POST /reviews/': { status: 201, data: {} } }))
    const user = userEvent.setup()
    renderApp(`/mes-demandes/${REQUEST_ID}`)

    await user.click(await screen.findByRole('button', { name: 'Publier mon avis' }, LAZY))
    expect(await screen.findByText('Attribuez une note de 1 à 5 à chaque critère.')).toBeInTheDocument()
    expect(requests.some((r) => r.method === 'POST' && r.url === '/reviews/')).toBe(false)

    for (const group of screen.getAllByRole('group')) {
      await user.click(within(group).getByLabelText('4 sur 5'))
    }
    await user.type(screen.getByLabelText('Commentaire (facultatif)'), 'Très belle robe.')
    await user.click(screen.getByRole('button', { name: 'Publier mon avis' }))

    expect(await screen.findByText(/votre avis a été publié sur le profil de Akouvi K\./)).toBeInTheDocument()
    const post = requests.find((r) => r.method === 'POST' && r.url === '/reviews/')
    expect(post?.data).toMatchObject({
      request: REQUEST_ID,
      rating_overall: 4,
      rating_quality: 4,
      rating_timeliness: 4,
      rating_communication: 4,
      rating_professionalism: 4,
      comment: 'Très belle robe.',
    })
  })

  it('n’affiche pas le formulaire pour une prestation déjà évaluée', async () => {
    signedIn(makeUser(), {
      ...completedRoutes(),
      [`GET /service-requests/${REQUEST_ID}/`]: { status: 200, data: { ...completed, can_review: false, review_id: 'r1' } },
    })
    renderApp(`/mes-demandes/${REQUEST_ID}`)
    expect(await screen.findByText(/Vous avez déjà évalué cette prestation/, {}, LAZY)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Publier mon avis' })).not.toBeInTheDocument()
  })
})
