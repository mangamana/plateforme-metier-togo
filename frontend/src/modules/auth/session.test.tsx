import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { ROLES, emptyPage, makeUser, session, withExistingSession } from '../../test/authFixtures'
import { fakeApi, requests } from '../../test/fakeApi'
import { renderApp } from '../../test/renderApp'

const dashboardRoutes = {
  'GET /auth/roles/': { status: 200, data: ROLES },
  'GET /auth/role-requests/': { status: 200, data: emptyPage },
}

describe('Session', () => {
  it('restaure la session au chargement grâce au cookie (aucun jeton stocké)', async () => {
    withExistingSession()
    fakeApi({ 'POST /auth/refresh/': { status: 200, data: session() }, ...dashboardRoutes })
    renderApp('/mon-espace')

    expect(screen.getByRole('status')).toHaveTextContent('Chargement de votre session')
    expect(await screen.findByRole('heading', { name: 'Bonjour Ama !' })).toBeInTheDocument()
    const refresh = requests.find((r) => r.url === '/auth/refresh/')
    expect(refresh?.headers['X-Requested-With']).toBe('XMLHttpRequest')
  })

  it('n’appelle pas le serveur pour un visiteur sans session', () => {
    fakeApi({})
    renderApp('/services')
    expect(requests.filter((r) => r.url !== '/public-settings/')).toHaveLength(0) // le bandeau public est indépendant du formulaire
    expect(screen.getByRole('link', { name: 'Créer mon compte' })).toBeInTheDocument()
  })

  it('renvoie vers la connexion si la session ne peut pas être restaurée', async () => {
    withExistingSession()
    fakeApi({ 'POST /auth/refresh/': { status: 401, data: { code: 'session_expired', message: 'Expirée.' } } })
    const { router } = renderApp('/mon-espace')
    expect(await screen.findByRole('heading', { level: 1, name: 'Connexion' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/connexion')
  })

  it('renouvelle un jeton expiré puis rejoue la requête', async () => {
    withExistingSession()
    let refreshCount = 0
    fakeApi({
      'POST /auth/refresh/': () => {
        refreshCount += 1
        return { status: 200, data: session(makeUser(), `access-${refreshCount}`) }
      },
      'GET /auth/roles/': { status: 200, data: ROLES },
      // Le premier jeton est refusé ; le second (après renouvellement) est accepté.
      'GET /auth/role-requests/': (request) =>
        request.headers.Authorization === 'Bearer access-2'
          ? { status: 200, data: emptyPage }
          : { status: 401, data: { code: 'token_not_valid', message: 'Session expirée.' } },
    })
    renderApp('/mon-espace')

    expect(await screen.findByText('Activer un autre rôle')).toBeInTheDocument()
    await screen.findByRole('button', { name: 'Activer' })
    expect(refreshCount).toBe(2) // restauration initiale + renouvellement automatique
    expect(screen.queryByText('Votre session a expiré. Veuillez vous reconnecter.')).toBeNull()
  })

  it('gère une session expirée : retour à la connexion avec un message', async () => {
    fakeApi({
      'POST /auth/login/': { status: 200, data: session() },
      'POST /auth/refresh/': { status: 401, data: { code: 'session_expired', message: 'Expirée.' } },
      'GET /auth/roles/': { status: 200, data: ROLES },
      'GET /auth/role-requests/': { status: 401, data: { code: 'token_not_valid', message: 'Session expirée.' } },
    })
    const user = userEvent.setup()
    const { router } = renderApp('/connexion')
    await user.type(screen.getByLabelText('Numéro de téléphone'), '90123456')
    await user.type(screen.getByLabelText('Mot de passe'), 'secret-123')
    await user.click(screen.getByRole('button', { name: 'Se connecter' }))

    expect(await screen.findByText('Votre session a expiré. Veuillez vous reconnecter.')).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/connexion')
    expect(screen.getByRole('link', { name: 'Créer mon compte' })).toBeInTheDocument()
  })

  it('déconnecte l’utilisateur et révoque la session côté serveur', async () => {
    withExistingSession()
    fakeApi({
      'POST /auth/refresh/': { status: 200, data: session() },
      'POST /auth/logout/': { status: 204 },
      ...dashboardRoutes,
    })
    const user = userEvent.setup()
    const { router } = renderApp('/mon-espace')
    await screen.findByRole('heading', { name: 'Bonjour Ama !' })

    await user.click(screen.getByRole('button', { name: 'Se déconnecter' }))

    expect(await screen.findByText('Vous avez été déconnecté.')).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/connexion')
    const logout = requests.find((r) => r.url === '/auth/logout/')
    expect(logout?.method).toBe('POST')
    expect(logout?.headers['X-Requested-With']).toBe('XMLHttpRequest')

    // Plus d'accès aux pages privées.
    await router.navigate('/mon-espace')
    expect(await screen.findByRole('heading', { level: 1, name: 'Connexion' })).toBeInTheDocument()
  })
})

describe('Espace utilisateur et rôles', () => {
  it('affiche les informations, le statut de vérification et les rôles actifs', async () => {
    withExistingSession()
    const user = makeUser({
      phone_verified: false,
      roles: [
        { code: 'CLIENT', name: 'Client', assignment_policy: 'SELF_SERVICE', granted_at: '2026-10-31T08:00:00Z' },
        {
          code: 'PROFESSIONAL',
          name: 'Professionnel / artisan',
          assignment_policy: 'SELF_SERVICE',
          granted_at: '2026-10-31T09:00:00Z',
        },
      ],
    })
    fakeApi({ 'POST /auth/refresh/': { status: 200, data: session(user) }, ...dashboardRoutes })
    const ue = userEvent.setup()
    renderApp('/mon-espace')

    await screen.findByRole('heading', { name: 'Bonjour Ama !' })
    expect(screen.getByText('+228 90 12 34 56')).toBeInTheDocument()
    expect(screen.getByText('Non vérifié')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Vérifier mon numéro' })).toHaveAttribute('href', '/verification-telephone')

    const tabs = within(screen.getByRole('tablist', { name: 'Choisir mon espace actif' })).getAllByRole('tab')
    expect(tabs.map((tab) => tab.textContent)).toEqual(['Client', 'Professionnel / artisan'])

    await ue.click(tabs[1])
    expect(screen.getByRole('tabpanel')).toHaveTextContent('Espace professionnel')
    // Phase 3 : l'espace professionnel existe ; les fonctions à venir restent annoncées comme telles.
    expect(within(screen.getByRole('tabpanel')).getByRole('link', { name: 'Ouvrir mon espace professionnel' })).toHaveAttribute(
      'href',
      '/espace-professionnel',
    )
    expect(screen.getByRole('tabpanel')).toHaveTextContent('Prochainement dans cet espace')
  })

  it('active un rôle libre et ne propose jamais les rôles réservés', async () => {
    withExistingSession()
    const learnerRole = {
      code: 'LEARNER' as const,
      name: 'Apprenant',
      assignment_policy: 'SELF_SERVICE' as const,
      granted_at: '2026-10-31T10:00:00Z',
    }
    let meCalls = 0
    fakeApi({
      'POST /auth/refresh/': { status: 200, data: session() },
      ...dashboardRoutes,
      'POST /auth/role-requests/': {
        status: 201,
        data: { id: 'r1', status: 'APPROVED', auto_approved: true, requested_role: ROLES[1] },
      },
      'GET /auth/me/': () => {
        meCalls += 1
        return { status: 200, data: makeUser({ roles: [...makeUser().roles, learnerRole] }) }
      },
    })
    const user = userEvent.setup()
    renderApp('/mon-espace')
    await screen.findByText('Activer un autre rôle')

    expect(screen.queryByText('Administrateur')).toBeNull()
    expect(await screen.findByRole('button', { name: 'Demander ce rôle' })).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Activer' }))

    expect(await screen.findByText('Le rôle « Apprenant » est activé.')).toBeInTheDocument()
    expect(requests.find((r) => r.method === 'POST' && r.url === '/auth/role-requests/')?.data).toEqual({
      role: 'LEARNER',
      reason: '',
    })
    expect(meCalls).toBe(1)
    expect(await screen.findByRole('tab', { name: 'Apprenant' })).toBeInTheDocument()
  })
})
