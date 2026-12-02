import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { makeUser, session, withExistingSession } from '../../test/authFixtures'
import { fakeApi, requests } from '../../test/fakeApi'
import { makeProfile, professionalUser, publicProfile } from '../../test/profileFixtures'
import { renderApp } from '../../test/renderApp'

const LAZY = { timeout: 10_000 }

function asProfessional(routes: Parameters<typeof fakeApi>[0], user = professionalUser) {
  withExistingSession()
  fakeApi({ 'POST /auth/refresh/': { status: 200, data: session(user) }, ...routes })
}

describe('Espace professionnel — accès', () => {
  it('redirige un visiteur vers la connexion (route protégée)', async () => {
    fakeApi({})
    const { router } = renderApp('/espace-professionnel/portfolio')
    expect(await screen.findByRole('heading', { level: 1, name: 'Connexion' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/connexion')
  })

  it('invite à activer le rôle Professionnel sans appeler l’API des profils', async () => {
    asProfessional({}, makeUser())
    renderApp('/espace-professionnel')
    expect(await screen.findByText(/Activez d’abord le rôle « Professionnel/, {}, LAZY)).toBeInTheDocument()
    expect(requests.some((r) => r.url.startsWith('/profiles/'))).toBe(false)
  })

  it('propose de créer le profil puis affiche le tableau de bord', async () => {
    let created = false
    asProfessional({
      'GET /profiles/me/': () =>
        created ? { status: 200, data: makeProfile() } : { status: 404, data: { code: 'profile_not_found', message: 'Aucun profil.' } },
      'POST /profiles/': () => {
        created = true
        return { status: 201, data: makeProfile() }
      },
    })
    const user = userEvent.setup()
    renderApp('/espace-professionnel')

    await user.click(await screen.findByRole('button', { name: 'Créer mon profil professionnel' }, LAZY))
    expect(await screen.findByRole('progressbar', { name: 'Complétion du profil' })).toHaveAttribute('aria-valuenow', '0')
    expect(screen.getByRole('heading', { name: 'Ama Mensah' })).toBeInTheDocument()
    expect(screen.getByText('Brouillon')).toBeInTheDocument()
  })
})

describe('Tableau de bord professionnel', () => {
  it('affiche uniquement des données réelles renvoyées par l’API', async () => {
    const profile = makeProfile(
      {
        public_location: 'Golfe, Maritime',
        main_profession: publicProfile.main_profession,
        counts: { skills: 4, experiences: 2, qualifications: 1, languages: 2, service_areas: 3, portfolio_total: 6, portfolio_public: 5 },
      },
      ['presentation', 'main_profession', 'skills', 'location'],
    )
    asProfessional({ 'GET /profiles/me/': { status: 200, data: profile } })
    renderApp('/espace-professionnel')

    expect(await screen.findByRole('progressbar', {}, LAZY)).toHaveAttribute('aria-valuenow', '50')
    expect(screen.getByText('Couturier / Couturière')).toBeInTheDocument()
    expect(screen.getByText('Golfe, Maritime')).toBeInTheDocument()
    const stat = (label: string) => screen.getByText(label).previousElementSibling?.textContent
    expect(stat('Réalisations publiques')).toBe('5')
    expect(stat('Compétences')).toBe('4')
    expect(stat('Expériences et qualifications')).toBe('3')
    const missing = within(screen.getByRole('list', { name: 'À compléter' }))
    expect(missing.getByText(/Photo de profil/)).toBeInTheDocument()
    expect(missing.queryByText(/Métier principal/)).toBeNull()
  })

  it('met à jour la disponibilité', async () => {
    asProfessional({
      'GET /profiles/me/': { status: 200, data: makeProfile() },
      'PATCH /profiles/me/availability/': {
        status: 200,
        data: makeProfile({ availability_status: 'BUSY', availability_updated_at: '2026-10-31T09:00:00Z' }),
      },
    })
    const user = userEvent.setup()
    renderApp('/espace-professionnel')
    await user.selectOptions(await screen.findByLabelText('Ma disponibilité', {}, LAZY), 'BUSY')
    await user.click(screen.getByRole('button', { name: 'Mettre à jour' }))
    expect(await screen.findByText('Disponibilité mise à jour.')).toBeInTheDocument()
    expect(requests.find((r) => r.url === '/profiles/me/availability/')?.data).toEqual({
      availability_status: 'BUSY',
      availability_message: '',
    })
  })
})

describe('Éditeur de profil', () => {
  it('étape 1 : valide les champs puis enregistre progressivement', async () => {
    asProfessional({
      'GET /profiles/me/': { status: 200, data: makeProfile() },
      'PATCH /profiles/me/': (request) => ({ status: 200, data: makeProfile(request.data as object) }),
    })
    const user = userEvent.setup()
    const { router } = renderApp('/espace-professionnel/profil')

    await user.type(await screen.findByLabelText('Site web', { exact: false }, LAZY), 'pas-une-adresse')
    await user.click(screen.getByRole('button', { name: 'Enregistrer et continuer' }))
    expect(await screen.findByText('Adresse web invalide (commence par https://).')).toBeInTheDocument()
    expect(requests.some((r) => r.method === 'PATCH')).toBe(false)

    await user.clear(screen.getByLabelText('Site web', { exact: false }))
    await user.type(screen.getByLabelText('Intitulé professionnel'), 'Couturière')
    await user.type(screen.getByLabelText('Années d’expérience', { exact: false }), '12')
    await user.click(screen.getByRole('button', { name: 'Enregistrer et continuer' }))

    await waitFor(() => expect(router.state.location.search).toBe('?etape=2'))
    expect(requests.find((r) => r.method === 'PATCH')?.data).toMatchObject({
      professional_title: 'Couturière',
      years_of_experience: 12,
      website: '',
    })
    expect(await screen.findByRole('heading', { name: /Étape 2 sur 8/ })).toBeInTheDocument()
  })

  it('étape 6 : charge les localités en cascade depuis l’API', async () => {
    asProfessional({
      'GET /profiles/me/': { status: 200, data: makeProfile() },
      'GET /locations/regions/': {
        status: 200,
        data: [{ id: 3, name: 'Maritime', location_type: 'REGION', location_type_label: 'Région', parent_id: 1, country_code: 'TG', path_label: 'Maritime' }],
      },
      'GET /locations/prefectures/': { status: 200, data: [] },
      'GET /profiles/me/service-areas/': { status: 200, data: [] },
    })
    const user = userEvent.setup()
    renderApp('/espace-professionnel/profil?etape=6')
    const region = await screen.findByLabelText('Région', {}, LAZY)
    await screen.findByRole('option', { name: 'Maritime' })
    await user.selectOptions(region, '3')
    expect(await screen.findByText(/seront ajoutés à partir du référentiel officiel/)).toBeInTheDocument()
    expect(requests.find((r) => r.url === '/locations/prefectures/')).toBeDefined()
    expect(screen.getByLabelText(/Adresse précise \(privée\)/)).toBeInTheDocument()
  })
})

describe('Compétences', () => {
  it('recherche une compétence existante, l’ajoute avec un niveau, puis la supprime', async () => {
    let mine: object[] = []
    asProfessional({
      'GET /profiles/me/': { status: 200, data: makeProfile() },
      'GET /skills/': { status: 200, data: [{ id: 7, name: "Soudure à l'arc", status: 'VALIDATED' }] },
      'GET /profiles/me/skills/': () => ({ status: 200, data: mine }),
      'POST /profiles/me/skills/': () => {
        mine = [
          { id: 1, skill: { id: 7, name: "Soudure à l'arc", status: 'VALIDATED' }, level: 'EXPERT', level_label: 'Expert', years_of_practice: null, description: '', is_primary: false },
        ]
        return { status: 201, data: mine[0] }
      },
      'DELETE /profiles/me/skills/1/': () => {
        mine = []
        return { status: 204 }
      },
    })
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    const user = userEvent.setup()
    renderApp('/espace-professionnel/competences')

    await user.selectOptions(await screen.findByLabelText('Niveau déclaré', {}, LAZY), 'EXPERT')
    await user.type(screen.getByLabelText('Rechercher une compétence'), 'soud')
    const found = within(await screen.findByRole('list', { name: 'Compétences trouvées' }))
    await user.click(await found.findByRole('button', { name: 'Ajouter' }))

    expect(await screen.findByText("« Soudure à l'arc » ajoutée à votre profil.")).toBeInTheDocument()
    expect(requests.find((r) => r.method === 'POST' && r.url === '/profiles/me/skills/')?.data).toEqual({ skill_id: 7, level: 'EXPERT' })
    const list = within(screen.getByRole('list', { name: 'Mes compétences' }))
    await user.click(await list.findByRole('button', { name: "Supprimer Soudure à l'arc" }))
    await waitFor(() => expect(screen.getByText('Aucune compétence pour le moment.')).toBeInTheDocument())
  })
})

describe('Portfolio', () => {
  it('crée une réalisation, téléverse un média et supprime avec confirmation', async () => {
    const item = {
      id: 'item-1', title: 'Robe en wax', description: '', profession: null, category: null, completion_date: null,
      location_label: '', is_featured: false, visibility_status: 'PUBLIC', sort_order: 0, cover_id: null, media: [],
      created_at: '', updated_at: '',
    }
    let items: object[] = []
    asProfessional({
      'GET /profiles/me/': { status: 200, data: makeProfile() },
      'GET /profiles/me/portfolio/': () => ({ status: 200, data: items }),
      'POST /profiles/me/portfolio/': () => {
        items = [item]
        return { status: 201, data: item }
      },
      'POST /profiles/me/portfolio/item-1/media/': { status: 201, data: { id: 'm1' } },
      'DELETE /profiles/me/portfolio/item-1/': () => {
        items = []
        return { status: 204 }
      },
    })
    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(true)
    const user = userEvent.setup()
    renderApp('/espace-professionnel/portfolio')

    await user.click(await screen.findByRole('button', { name: 'Ajouter une réalisation' }, LAZY))
    await user.type(screen.getByLabelText('Titre'), 'Robe en wax')
    await user.click(screen.getByRole('button', { name: 'Créer la réalisation' }))
    expect(await screen.findByRole('heading', { name: 'Robe en wax' })).toBeInTheDocument()
    expect(requests.find((r) => r.method === 'POST' && r.url === '/profiles/me/portfolio/')?.data).toMatchObject({
      title: 'Robe en wax',
      visibility_status: 'PUBLIC',
    })

    const file = new File([new Uint8Array([0xff, 0xd8, 0xff])], 'photo.jpg', { type: 'image/jpeg' })
    await user.upload(screen.getByLabelText('Ajouter des médias à Robe en wax'), file)
    await waitFor(() => {
      const upload = requests.find((r) => r.url === '/profiles/me/portfolio/item-1/media/')
      expect(upload?.data).toBeInstanceOf(FormData)
    })

    await user.click(screen.getByRole('button', { name: 'Supprimer Robe en wax' }))
    expect(confirm).toHaveBeenCalledWith(expect.stringContaining('définitive'))
    expect(await screen.findByText('Aucune réalisation pour le moment.')).toBeInTheDocument()
  })
})

describe('Profil public', () => {
  it('affiche le profil avec les statuts réels et sans donnée privée', async () => {
    fakeApi({ 'GET /profiles/ama-mensah/': { status: 200, data: publicProfile } })
    renderApp('/professionnels/ama-mensah')
    expect(await screen.findByRole('heading', { level: 1, name: 'Ama Mensah' }, LAZY)).toBeInTheDocument()
    await userEvent.setup().click(screen.getByRole('tab', { name: 'Infos et avis' }))
    expect(screen.getByText('Téléphone vérifié')).toBeInTheDocument()
    expect(screen.getByText('Déclarée (non vérifiée)')).toBeInTheDocument()
    // Localisation approximative (en-tête, et zone d'intervention par défaut).
    expect(screen.getAllByText('Golfe, Maritime').length).toBeGreaterThan(0)
    expect(screen.getByText(/5 000 – 25 000 FCFA/)).toBeInTheDocument()
    expect(screen.getByText('Niveaux déclarés par le professionnel (non certifiés).')).toBeInTheDocument()
    expect(screen.queryByText(/Identité vérifiée/)).toBeNull()
    expect(screen.getByRole('link', { name: 'Connectez-vous' })).toBeInTheDocument()
  })

  it('affiche « Profil introuvable » pour un profil non publié', async () => {
    fakeApi({ 'GET /profiles/inconnu/': { status: 404, data: { code: 'not_found', message: 'Introuvable.' } } })
    renderApp('/professionnels/inconnu')
    expect(await screen.findByRole('heading', { name: 'Profil introuvable' }, LAZY)).toBeInTheDocument()
  })
})

describe('Organisation', () => {
  it('crée le profil de l’organisation', async () => {
    let organization: object | null = null
    asProfessional({
      'GET /organizations/me/': () =>
        organization ? { status: 200, data: organization } : { status: 404, data: { code: 'organization_not_found', message: '' } },
      'GET /locations/regions/': { status: 200, data: [] },
      'POST /organizations/': (request) => {
        organization = {
          ...(request.data as object),
          id: 'o1', slug: 'atelier-dzidzo', organization_type_label: 'Atelier', logo_url: null, cover_image_url: null,
          location_label: '', verification_status: 'UNVERIFIED', verification_status_label: 'Non vérifiée',
        }
        return { status: 201, data: organization }
      },
    })
    const user = userEvent.setup()
    renderApp('/mon-organisation')
    await user.type(await screen.findByLabelText('Nom de l’organisation', {}, LAZY), 'Atelier Dzidzo')
    await user.click(screen.getByRole('button', { name: 'Créer mon organisation' }))
    expect(await screen.findByText('Organisation créée.')).toBeInTheDocument()
    expect(screen.getByText('Non vérifiée')).toBeInTheDocument()
    expect(requests.find((r) => r.url === '/organizations/')?.data).toMatchObject({
      organization_name: 'Atelier Dzidzo',
      organization_type: 'WORKSHOP',
      location: null,
    })
  })
})
