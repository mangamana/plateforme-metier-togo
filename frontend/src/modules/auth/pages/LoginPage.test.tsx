import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { ROLES, emptyPage, makeUser, session } from '../../../test/authFixtures'
import { fakeApi, requests } from '../../../test/fakeApi'
import { renderApp } from '../../../test/renderApp'

const dashboardRoutes = {
  'GET /auth/roles/': { status: 200, data: ROLES },
  'GET /auth/role-requests/': { status: 200, data: emptyPage },
}

async function fillLogin(user: ReturnType<typeof userEvent.setup>, phone = '90 12 34 56', password = 'secret-123') {
  await user.type(screen.getByLabelText('Numéro de téléphone'), phone)
  await user.type(screen.getByLabelText('Mot de passe'), password)
  await user.click(screen.getByRole('button', { name: 'Se connecter' }))
}

describe('Connexion', () => {
  it('affiche le formulaire complet', () => {
    renderApp('/connexion')
    expect(screen.getByRole('heading', { level: 1, name: 'Connexion' })).toBeInTheDocument()
    expect(screen.getByLabelText('Indicatif pays')).toHaveValue('TG')
    expect(screen.getByLabelText('Numéro de téléphone')).toBeInTheDocument()
    expect(screen.getByLabelText('Mot de passe')).toHaveAttribute('type', 'password')
    expect(screen.getByRole('link', { name: 'Mot de passe oublié ?' })).toHaveAttribute('href', '/mot-de-passe-oublie')
    expect(screen.getByRole('link', { name: 'Créer un compte' })).toHaveAttribute('href', '/inscription')
  })

  it('valide les champs avant tout envoi', async () => {
    fakeApi({})
    const user = userEvent.setup()
    renderApp('/connexion')
    await user.click(screen.getByRole('button', { name: 'Se connecter' }))
    expect(await screen.findByText('Le numéro de téléphone est obligatoire.')).toBeInTheDocument()
    expect(screen.getByText('Le mot de passe est obligatoire.')).toBeInTheDocument()
    expect(requests.filter((r) => r.url !== '/public-settings/')).toHaveLength(0) // le bandeau public est indépendant du formulaire
  })

  it('permet d’afficher et de masquer le mot de passe', async () => {
    const user = userEvent.setup()
    renderApp('/connexion')
    await user.click(screen.getByRole('button', { name: 'Afficher le mot de passe' }))
    expect(screen.getByLabelText('Mot de passe')).toHaveAttribute('type', 'text')
    await user.click(screen.getByRole('button', { name: 'Masquer le mot de passe' }))
    expect(screen.getByLabelText('Mot de passe')).toHaveAttribute('type', 'password')
  })

  it('connecte l’utilisateur, envoie le numéro au format international et ouvre son espace', async () => {
    fakeApi({ 'POST /auth/login/': { status: 200, data: session() }, ...dashboardRoutes })
    const user = userEvent.setup()
    const { router } = renderApp('/connexion')

    await fillLogin(user)

    expect(await screen.findByRole('heading', { name: 'Bonjour Ama !' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/mon-espace')
    const loginCall = requests.find((r) => r.url === '/auth/login/')
    expect(loginCall?.data).toEqual({ phone_number: '+22890123456', password: 'secret-123' })
    // L'en-tête reflète la session ; aucun jeton n'est écrit dans le stockage du navigateur.
    expect(screen.getAllByRole('link', { name: /Mon espace/ }).length).toBeGreaterThan(0)
    expect(JSON.stringify({ ...window.localStorage })).not.toContain('access-1')
  })

  it('affiche le message du serveur pour des identifiants incorrects', async () => {
    fakeApi({
      'POST /auth/login/': {
        status: 401,
        data: { code: 'invalid_credentials', message: 'Numéro de téléphone ou mot de passe incorrect.' },
      },
    })
    const user = userEvent.setup()
    const { router } = renderApp('/connexion')
    await fillLogin(user)

    expect(await screen.findByRole('alert')).toHaveTextContent('Numéro de téléphone ou mot de passe incorrect.')
    expect(router.state.location.pathname).toBe('/connexion')
    // Une erreur d'identifiants ne déclenche jamais de renouvellement de session.
    expect(requests.some((r) => r.url === '/auth/refresh/')).toBe(false)
  })

  it('affiche le verrouillage temporaire du numéro', async () => {
    fakeApi({
      'POST /auth/login/': {
        status: 429,
        data: { code: 'account_locked', message: 'Trop de tentatives de connexion. Réessayez dans quelques minutes.' },
      },
    })
    const user = userEvent.setup()
    renderApp('/connexion')
    await fillLogin(user)
    expect(await screen.findByRole('alert')).toHaveTextContent('Trop de tentatives')
  })
})

describe('Protection des routes', () => {
  it('redirige un visiteur vers la connexion puis le ramène à la page demandée', async () => {
    fakeApi({ 'POST /auth/login/': { status: 200, data: session() } })
    const user = userEvent.setup()
    const { router } = renderApp('/mon-compte')

    expect(await screen.findByRole('heading', { level: 1, name: 'Connexion' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/connexion')

    await fillLogin(user)
    expect(await screen.findByRole('heading', { name: 'Gérer mon compte' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/mon-compte')
  })

  it('renvoie un utilisateur connecté vers son espace s’il ouvre la page de connexion', async () => {
    fakeApi({ 'POST /auth/login/': { status: 200, data: session() }, ...dashboardRoutes })
    const user = userEvent.setup()
    const { router } = renderApp('/connexion')
    await fillLogin(user)
    await screen.findByRole('heading', { name: 'Bonjour Ama !' })

    await router.navigate('/connexion')
    await waitFor(() => expect(router.state.location.pathname).toBe('/mon-espace'), { timeout: 3000 })
    // L'URL change avant le rendu : on attend la page elle-même.
    expect(await screen.findByRole('heading', { name: 'Bonjour Ama !' }, { timeout: 3000 })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { level: 1, name: 'Connexion' })).toBeNull()
  })

  it('refuse la page d’administration à un utilisateur non administrateur', async () => {
    fakeApi({ 'POST /auth/login/': { status: 200, data: session(makeUser()) }, ...dashboardRoutes })
    const user = userEvent.setup()
    const { router } = renderApp('/connexion')
    await fillLogin(user)
    await screen.findByRole('heading', { name: 'Bonjour Ama !' })

    await router.navigate('/mon-espace/administration/demandes-de-role')
    expect(await screen.findByRole('heading', { name: 'Accès refusé' })).toBeInTheDocument()
    expect(within(screen.getByRole('main')).getByRole('link', { name: 'Retour à mon espace' })).toBeInTheDocument()
  })
})
