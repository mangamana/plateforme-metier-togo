import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { makeUser, session, withExistingSession } from '../../test/authFixtures'
import { fakeApi, requests } from '../../test/fakeApi'
import { renderApp } from '../../test/renderApp'
import { page } from '../../test/servicesFixtures'
import {
  APPLICATION_ID, TRAINING_ID, learnerUser, makeApplication, makeManagedTraining, makeManagerApplication,
  makeModule, makeSkill, makeTrainingCard, makeTrainingDetail, trainerUser,
} from '../../test/trainingFixtures'
import type { CurrentUser } from '../../types/auth'

const LAZY = { timeout: 10_000 }
const CATEGORIES = [{ id: 1, name: 'Artisanat et textile', slug: 'artisanat', icon: '', open_trainings: 3 }]

function signedIn(user: CurrentUser, routes: Parameters<typeof fakeApi>[0] = {}) {
  withExistingSession()
  fakeApi({
    'POST /auth/refresh/': { status: 200, data: session(user) },
    '/trainings/categories/': { status: 200, data: CATEGORIES },
    '/professions/categories/': { status: 200, data: CATEGORIES },
    '/locations/regions/': { status: 200, data: [] },
    '/messages/unread-count/': { status: 404 },
    '/notifications/unread-count/': { status: 404 },
    ...routes,
  })
}

describe('Catalogue des formations', () => {
  it('affiche les formations renvoyées par l’API (aucune donnée statique)', async () => {
    fakeApi({
      '/trainings/categories/': { status: 200, data: CATEGORIES },
      'GET /trainings/': { status: 200, data: page([makeTrainingCard(), makeTrainingCard({ id: 'b', title: 'Soudure à l’arc', price: 0, is_free: true, seats_left: 0, status: 'FULL' })]) },
    })
    renderApp('/formations')
    expect(await screen.findByRole('heading', { level: 1, name: 'Formations' }, LAZY)).toBeInTheDocument()
    expect(await screen.findByText('Initiation à la couture sur mesure')).toBeInTheDocument()
    expect(screen.getByText('25 000 FCFA')).toBeInTheDocument()
    expect(screen.getByText('Gratuit')).toBeInTheDocument()
    expect(screen.getByText('Aucune place disponible')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Initiation à la couture sur mesure' })).toHaveAttribute('href', `/formations/${TRAINING_ID}`)
  })

  it('transmet les filtres au serveur et ne garde que les valeurs renseignées', async () => {
    fakeApi({ '/trainings/categories/': { status: 200, data: CATEGORIES }, 'GET /trainings/': { status: 200, data: page([]) } })
    const user = userEvent.setup()
    renderApp('/formations')
    await user.click(await screen.findByRole('button', { name: /Filtres/ }, LAZY))
    await user.selectOptions(screen.getByLabelText('Niveau'), 'ADVANCED')
    await user.click(screen.getByRole('checkbox', { name: 'Formations gratuites' }))
    await waitFor(() => {
      const last = [...requests].reverse().find((r) => r.url === '/trainings/')
      expect(last?.params).toMatchObject({ level: 'ADVANCED', free: 'true' })
    })
    const last = [...requests].reverse().find((r) => r.url === '/trainings/')
    expect(last?.params).not.toHaveProperty('modality')
    expect(await screen.findByText('Aucune formation ne correspond')).toBeInTheDocument()
  })

  it('signale une erreur de chargement avec un bouton Réessayer', async () => {
    fakeApi({ '/trainings/categories/': { status: 200, data: [] }, 'GET /trainings/': { status: 500, data: { code: 'server_error', message: 'Erreur serveur.' } } })
    renderApp('/formations')
    expect(await screen.findByRole('alert', {}, LAZY)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Réessayer' })).toBeInTheDocument()
  })
})

describe('Détail d’une formation et candidature', () => {
  const detail = (extra = {}) => ({ [`GET /trainings/${TRAINING_ID}/`]: { status: 200, data: makeTrainingDetail(extra) } })

  it('invite un visiteur à se connecter et ne montre aucun formulaire', async () => {
    fakeApi(detail())
    renderApp(`/formations/${TRAINING_ID}`)
    expect(await screen.findByRole('heading', { level: 1, name: 'Initiation à la couture sur mesure' }, LAZY)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Se connecter pour postuler' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Envoyer ma candidature' })).not.toBeInTheDocument()
    expect(screen.getByText('Semaine 1 : mesures. Semaine 2 : coupe.')).toBeInTheDocument()
    expect(document.body.textContent).not.toMatch(/\+228/)
  })

  it('propose d’activer le rôle Apprenant sans l’imposer', async () => {
    signedIn(makeUser(), detail())
    renderApp(`/formations/${TRAINING_ID}`)
    expect(await screen.findByRole('button', { name: 'Activer le rôle Apprenant' }, LAZY)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Envoyer ma candidature' })).not.toBeInTheDocument()
  })

  it('valide puis envoie la candidature d’un apprenant', async () => {
    signedIn(learnerUser, {
      ...detail(),
      [`POST /trainings/${TRAINING_ID}/applications/`]: { status: 201, data: makeApplication() },
    })
    const user = userEvent.setup()
    renderApp(`/formations/${TRAINING_ID}`)
    await user.click(await screen.findByRole('button', { name: 'Envoyer ma candidature' }, LAZY))
    expect(await screen.findByText('Expliquez votre motivation (10 caractères minimum).')).toBeInTheDocument()
    expect(requests.some((r) => r.method === 'POST' && r.url.includes('/applications/'))).toBe(false)

    await user.type(screen.getByLabelText('Pourquoi souhaitez-vous suivre cette formation ?'), 'Je veux ouvrir mon propre atelier.')
    await user.click(screen.getByRole('button', { name: 'Envoyer ma candidature' }))
    await waitFor(() => expect(requests.some((r) => r.method === 'POST' && r.url.includes('/applications/'))).toBe(true))
    const post = requests.find((r) => r.method === 'POST' && r.url.includes('/applications/'))
    expect(post?.data).toMatchObject({ motivation: 'Je veux ouvrir mon propre atelier.', experience: '' })
  })

  it('affiche l’erreur du serveur en cas de doublon', async () => {
    signedIn(learnerUser, {
      ...detail(),
      [`POST /trainings/${TRAINING_ID}/applications/`]: { status: 409, data: { code: 'application_exists', message: 'Vous avez déjà postulé à cette formation.' } },
    })
    const user = userEvent.setup()
    renderApp(`/formations/${TRAINING_ID}`)
    await user.type(await screen.findByLabelText('Pourquoi souhaitez-vous suivre cette formation ?', {}, LAZY), 'Je veux apprendre la couture.')
    await user.click(screen.getByRole('button', { name: 'Envoyer ma candidature' }))
    expect(await screen.findByText('Vous avez déjà postulé à cette formation.')).toBeInTheDocument()
  })

  it('bloque la candidature à une formation complète et montre le statut d’une candidature existante', async () => {
    signedIn(learnerUser, detail({ status: 'FULL', seats_left: 0, apply_blocked_reason: 'Cette formation est complète.' }))
    renderApp(`/formations/${TRAINING_ID}`)
    expect(await screen.findByText('Cette formation est complète.', {}, LAZY)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Envoyer ma candidature' })).not.toBeInTheDocument()
  })

  it('affiche le statut d’une candidature déjà envoyée', async () => {
    signedIn(learnerUser, detail({ my_application: { id: APPLICATION_ID, status: 'WAITLISTED' } }))
    renderApp(`/formations/${TRAINING_ID}`)
    expect(await screen.findByText("Liste d'attente", {}, LAZY)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Envoyer ma candidature' })).not.toBeInTheDocument()
  })

  it('gère une formation introuvable', async () => {
    fakeApi({})
    renderApp(`/formations/${TRAINING_ID}`)
    expect(await screen.findByRole('alert', {}, LAZY)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Retour au catalogue' })).toBeInTheDocument()
  })
})

describe('Espace apprenant', () => {
  it('redirige un visiteur vers la connexion', async () => {
    fakeApi({})
    const { router } = renderApp('/mes-formations')
    expect(await screen.findByRole('heading', { level: 1, name: 'Connexion' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/connexion')
  })

  it('sépare « Mes apprentissages » et « Mes candidatures » sans inventer de progression', async () => {
    signedIn(learnerUser, {
      'GET /training-applications/': {
        status: 200,
        data: page([
          makeApplication({ id: 'a1', status: 'ACCEPTED', status_label: 'Acceptée', progress: { completed: 1, total: 4, percentage: 25 } }),
          makeApplication({ id: 'a2', status: 'ACCEPTED', status_label: 'Acceptée', training: { ...makeApplication().training, id: 'other', title: 'Soudure' }, progress: { completed: 0, total: 0, percentage: null } }),
          makeApplication({ id: 'a3', status: 'REJECTED', status_label: 'Refusée', training: { ...makeApplication().training, id: 'third', title: 'Maçonnerie' } }),
        ]),
      },
    })
    renderApp('/mes-formations')
    expect(await screen.findByRole('heading', { name: 'Mes apprentissages' }, LAZY)).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Mes candidatures' })).toBeInTheDocument()
    expect(screen.getByRole('progressbar', { name: /1 module\(s\) sur 4/ })).toHaveAttribute('aria-valuenow', '25')
    // Aucun module défini : pas de barre, pas de « 100 % » artificiel.
    expect(screen.getByText(/Aucun module défini pour l’instant/)).toBeInTheDocument()
    expect(screen.getAllByRole('progressbar')).toHaveLength(1)
    expect(screen.getByText('Maçonnerie')).toBeInTheDocument()
  })

  it('affiche le suivi détaillé : modules terminés, remarques, attestation', async () => {
    signedIn(learnerUser, {
      'GET /training-applications/': {
        status: 200,
        data: page([makeApplication({ status: 'ACCEPTED', status_label: 'Acceptée', trainer_remarks: 'Très appliquée.', certificate_id: 'c1', allowed_actions: ['cancel'], progress: { completed: 1, total: 2, percentage: 50 } })]),
      },
      '/training-progress/': {
        status: 200,
        data: {
          progress: { completed: 1, total: 2, percentage: 50 },
          modules: [makeModule({ completed: true }), makeModule({ id: 'm2', title: 'Coupe', position: 2, completed: false })],
          attendance: { present: 2, late: 0, absent: 1, excused: 0, sessions: 3 },
        },
      },
    })
    renderApp(`/mes-formations/${TRAINING_ID}`)
    expect(await screen.findByText('Prise de mesures', {}, LAZY)).toBeInTheDocument()
    expect(screen.getByLabelText('Terminé')).toBeInTheDocument()
    expect(screen.getByLabelText('Pas encore terminé')).toBeInTheDocument()
    expect(screen.getByText('Très appliquée.')).toBeInTheDocument()
    expect(screen.getByText(/2 présent\(s\), 0 retard\(s\), 1 absence\(s\) sur 3 séance\(s\)/)).toBeInTheDocument()
    expect(screen.getByText(/ni un diplôme, ni une certification reconnue par l'État/)).toBeInTheDocument()
  })

  it('annule une candidature après confirmation', async () => {
    let cancelled = false
    signedIn(learnerUser, {
      'GET /training-applications/': { status: 200, data: page([makeApplication()]) },
      [`POST /training-applications/${APPLICATION_ID}/cancel/`]: () => {
        cancelled = true
        return { status: 200, data: makeManagerApplication({ status: 'CANCELLED' }) }
      },
    })
    const user = userEvent.setup()
    renderApp(`/mes-formations/${TRAINING_ID}`)
    await user.click(await screen.findByRole('button', { name: 'Annuler ma candidature' }, LAZY))
    expect(cancelled).toBe(false)
    await user.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Annuler ma candidature' }))
    await waitFor(() => expect(cancelled).toBe(true))
  })

  it('liste les compétences acquises et permet de les rendre publiques', async () => {
    let body: unknown = null
    signedIn(learnerUser, {
      'GET /acquired-skills/': { status: 200, data: [makeSkill()] },
      'PATCH /acquired-skills/1/': (request) => {
        body = request.data
        return { status: 200, data: makeSkill({ is_public: true }) }
      },
    })
    const user = userEvent.setup()
    renderApp('/mes-competences')
    expect(await screen.findByText(/Patronage/, {}, LAZY)).toBeInTheDocument()
    await user.click(screen.getByRole('checkbox', { name: 'Afficher sur mon profil public' }))
    await waitFor(() => expect(body).toEqual({ is_public: true }))
  })
})

describe('Espace formateur', () => {
  it('invite à activer le rôle Formateur sans appeler les API de gestion', async () => {
    signedIn(makeUser())
    renderApp('/espace-formateur')
    expect(await screen.findByRole('button', { name: 'Activer le rôle Formateur' }, LAZY)).toBeInTheDocument()
    expect(requests.some((r) => r.url.startsWith('/trainings/mine'))).toBe(false)
  })

  it('affiche les cinq statistiques réelles et les formations', async () => {
    signedIn(trainerUser, {
      '/trainings/mine/stats/': { status: 200, data: { published_trainings: 2, total_trainings: 3, applications: 9, pending_applications: 4, accepted_learners: 5, completed_trainings: 1, in_progress_trainings: 0 } },
      'GET /trainings/mine/': { status: 200, data: page([makeManagedTraining()]) },
      '/training-invitations/': { status: 200, data: [] },
    })
    renderApp('/espace-formateur')
    expect(await screen.findByText('Formations publiées', {}, LAZY)).toBeInTheDocument()
    const stat = (label: string) => screen.getByText(label).previousElementSibling?.textContent
    expect(stat('Formations publiées')).toBe('2')
    expect(stat('Inscriptions reçues')).toBe('9')
    expect(stat('Candidatures en attente')).toBe('4')
    expect(stat('Apprenants acceptés')).toBe('5')
    expect(stat('Formations terminées')).toBe('1')
    expect(await screen.findByText('2 candidature(s) en attente · 1/10 accepté(s)')).toBeInTheDocument()
  })

  it('valide le formulaire de formation avant tout envoi', async () => {
    signedIn(trainerUser)
    const user = userEvent.setup()
    renderApp('/espace-formateur/formations/nouvelle')
    await user.click(await screen.findByRole('button', { name: 'Enregistrer le brouillon' }, LAZY))
    expect(await screen.findByText('Le titre doit comporter au moins 5 caractères.')).toBeInTheDocument()
    expect(screen.getByText('Choisissez une catégorie.')).toBeInTheDocument()
    expect(requests.some((r) => r.method === 'POST' && r.url === '/trainings/')).toBe(false)
  })

  it('crée un brouillon avec les bonnes valeurs', async () => {
    signedIn(trainerUser, {
      'POST /trainings/': { status: 201, data: makeManagedTraining({ status: 'DRAFT', allowed_actions: ['edit', 'publish'] }) },
      [`GET /trainings/${TRAINING_ID}/`]: { status: 200, data: makeManagedTraining({ status: 'DRAFT', allowed_actions: ['edit', 'publish'] }) },
      '/trainings/': { status: 200, data: page([]) },
    })
    const user = userEvent.setup()
    const { router } = renderApp('/espace-formateur/formations/nouvelle')
    await user.type(await screen.findByLabelText('Titre de la formation', {}, LAZY), 'Initiation à la couture sur mesure')
    await user.selectOptions(await screen.findByLabelText('Catégorie professionnelle'), '1')
    await user.type(screen.getByLabelText('Nombre d’heures'), '60')
    await user.type(screen.getByLabelText('Nombre de places'), '10')
    await user.click(screen.getByRole('button', { name: 'Enregistrer le brouillon' }))
    await waitFor(() => expect(router.state.location.pathname).toBe(`/espace-formateur/formations/${TRAINING_ID}`))
    const post = requests.find((r) => r.method === 'POST' && r.url === '/trainings/')
    expect(post?.data).toMatchObject({ title: 'Initiation à la couture sur mesure', category: 1, duration_hours: 60, capacity: 10, price: 0, level: 'BEGINNER', as_center: false })
  })

  it('liste ce qui manque avant publication et publie', async () => {
    let published = false
    signedIn(trainerUser, {
      [`GET /trainings/${TRAINING_ID}/`]: () => ({
        status: 200,
        data: published
          ? makeManagedTraining({ status: 'PUBLISHED', allowed_actions: ['edit', 'suspend', 'cancel'] })
          : makeManagedTraining({ status: 'DRAFT', allowed_actions: ['edit', 'publish', 'delete', 'archive'], publication_errors: { program: ['Détaillez le programme (20 caractères minimum).'], capacity: ['Indiquez le nombre de places (au moins 1).'] } }),
      }),
      [`POST /trainings/${TRAINING_ID}/publish/`]: () => {
        published = true
        return { status: 200, data: makeManagedTraining({ status: 'PUBLISHED' }) }
      },
    })
    const user = userEvent.setup()
    renderApp(`/espace-formateur/formations/${TRAINING_ID}`)
    expect(await screen.findByText('Détaillez le programme (20 caractères minimum).', {}, LAZY)).toBeInTheDocument()
    expect(screen.getByText('Indiquez le nombre de places (au moins 1).')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Publier' }))
    await waitFor(() => expect(published).toBe(true))
    expect(await screen.findByRole('button', { name: 'Suspendre' })).toBeInTheDocument()
  })

  it('accepte une candidature et affiche l’erreur « formation complète » du serveur', async () => {
    let calls = 0
    signedIn(trainerUser, {
      [`GET /trainings/${TRAINING_ID}/`]: { status: 200, data: makeManagedTraining() },
      [`GET /trainings/${TRAINING_ID}/applications/`]: { status: 200, data: [makeManagerApplication()] },
      [`POST /training-applications/${APPLICATION_ID}/accept/`]: () => {
        calls += 1
        return { status: 409, data: { code: 'training_full', message: 'Toutes les places sont prises : placez le candidat en liste d’attente.' } }
      },
    })
    const user = userEvent.setup()
    renderApp(`/espace-formateur/formations/${TRAINING_ID}`)
    expect(await screen.findByText('Ama Dosseh', {}, LAZY)).toBeInTheDocument()
    expect(screen.getByText(/Je veux ouvrir mon atelier\./)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Accepter' }))
    expect(await screen.findByText(/Toutes les places sont prises/)).toBeInTheDocument()
    expect(calls).toBe(1)
  })

  it('un refus demande confirmation et transmet le message', async () => {
    let body: unknown = null
    signedIn(trainerUser, {
      [`GET /trainings/${TRAINING_ID}/`]: { status: 200, data: makeManagedTraining() },
      [`GET /trainings/${TRAINING_ID}/applications/`]: { status: 200, data: [makeManagerApplication()] },
      [`POST /training-applications/${APPLICATION_ID}/reject/`]: (request) => {
        body = request.data
        return { status: 200, data: makeManagerApplication({ status: 'REJECTED' }) }
      },
    })
    const user = userEvent.setup()
    renderApp(`/espace-formateur/formations/${TRAINING_ID}`)
    await user.click(await screen.findByRole('button', { name: 'Refuser' }, LAZY))
    const dialog = await screen.findByRole('dialog')
    await user.type(within(dialog).getByLabelText(/Message au candidat/), 'Profil inadapté')
    await user.click(within(dialog).getByRole('button', { name: 'Refuser' }))
    await waitFor(() => expect(body).toEqual({ note: 'Profil inadapté' }))
  })

  it('gère les modules : liste, ajout et message d’état vide', async () => {
    let created: unknown = null
    signedIn(trainerUser, {
      [`GET /trainings/${TRAINING_ID}/`]: { status: 200, data: makeManagedTraining() },
      [`GET /trainings/${TRAINING_ID}/applications/`]: { status: 200, data: [] },
      [`GET /trainings/${TRAINING_ID}/modules/`]: { status: 200, data: [] },
      [`POST /trainings/${TRAINING_ID}/modules/`]: (request) => {
        created = request.data
        return { status: 201, data: makeModule() }
      },
    })
    const user = userEvent.setup()
    renderApp(`/espace-formateur/formations/${TRAINING_ID}`)
    await user.click(await screen.findByRole('tab', { name: 'Modules' }, LAZY))
    expect(await screen.findByText('Aucun module')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Ajouter un module' }))
    await user.type(screen.getByLabelText('Titre du module'), 'Prise de mesures')
    await user.click(screen.getByRole('checkbox', { name: /Disponible pour les apprenants/ }))
    await user.click(screen.getByRole('button', { name: 'Ajouter le module' }))
    await waitFor(() => expect(created).toMatchObject({ title: 'Prise de mesures', status: 'AVAILABLE', estimated_minutes: null }))
  })

  it('suit un apprenant accepté : progression réelle et remarques', async () => {
    signedIn(trainerUser, {
      [`GET /trainings/${TRAINING_ID}/`]: { status: 200, data: makeManagedTraining({ status: 'IN_PROGRESS', allowed_actions: ['edit', 'complete', 'cancel'] }) },
      [`GET /trainings/${TRAINING_ID}/applications/`]: { status: 200, data: [makeManagerApplication({ status: 'ACCEPTED', learner: { id: 'l', name: 'Ama Dosseh', phone_number: '+22890000000' }, progress: { completed: 1, total: 2, percentage: 50 }, allowed_actions: ['complete'] })] },
      '/training-progress/': { status: 200, data: { progress: { completed: 1, total: 2, percentage: 50 }, modules: [makeModule({ completed: true })], attendance: { present: 0, late: 0, absent: 0, excused: 0, sessions: 0 } } },
    })
    const user = userEvent.setup()
    renderApp(`/espace-formateur/formations/${TRAINING_ID}`)
    await user.click(await screen.findByRole('tab', { name: 'Apprenants et suivi' }, LAZY))
    expect(await screen.findByRole('progressbar', { name: /1\/2 module/ })).toHaveAttribute('aria-valuenow', '50')
    expect(screen.getByText('+22890000000')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Ouvrir le suivi' }))
    expect(await screen.findByRole('checkbox', { name: 'Prise de mesures' })).toBeChecked()
    expect(screen.getByRole('button', { name: 'Valider la fin de formation' })).toBeInTheDocument()
  })
})

describe('Vérification d’une attestation', () => {
  const verification = {
    valid: true, code: 'ART-ABCDE-FGHJK', issued_at: '2026-12-21T09:00:00Z', revoked_at: null, learner_name: 'Ama Dosseh',
    training_title: 'Initiation à la couture sur mesure', provider_name: 'Kossi A.', start_date: '2026-12-01', end_date: '2027-01-30',
    skills: [{ name: 'Patronage', level: 'Débutant' }], notice: 'Attestation de suivi.',
  }

  it('confirme une attestation authentique sans connexion, en précisant sa nature', async () => {
    fakeApi({ '/training-certificates/verify/ART-ABCDE-FGHJK/': { status: 200, data: verification } })
    renderApp('/verification-attestation/ART-ABCDE-FGHJK')
    expect(await screen.findByText('Attestation authentique', {}, LAZY)).toBeInTheDocument()
    expect(screen.getByText('Ama Dosseh')).toBeInTheDocument()
    expect(screen.getByText(/ni un diplôme, ni une certification reconnue par l'État/)).toBeInTheDocument()
  })

  it('signale une attestation révoquée', async () => {
    fakeApi({ '/training-certificates/verify/ART-ABCDE-FGHJK/': { status: 200, data: { ...verification, valid: false, revoked_at: '2027-01-02T09:00:00Z' } } })
    renderApp('/verification-attestation/ART-ABCDE-FGHJK')
    expect(await screen.findByText('Attestation annulée', {}, LAZY)).toBeInTheDocument()
    expect(screen.getByText(/révoquée par l’administration/)).toBeInTheDocument()
  })

  it('refuse un identifiant inconnu', async () => {
    fakeApi({ '/training-certificates/verify/ART-ZZZZZ-ZZZZZ/': { status: 404, data: { code: 'certificate_not_found', message: 'Aucune attestation ne correspond à cet identifiant.' } } })
    renderApp('/verification-attestation/ART-ZZZZZ-ZZZZZ')
    expect(await screen.findByText(/Aucune attestation ne correspond à cet identifiant\./, {}, LAZY)).toBeInTheDocument()
    expect(screen.queryByText('Attestation authentique')).not.toBeInTheDocument()
  })
})
