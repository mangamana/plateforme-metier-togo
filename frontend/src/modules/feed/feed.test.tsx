import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { makeUser, session, withExistingSession } from '../../test/authFixtures'
import { fakeApi, requests } from '../../test/fakeApi'
import { renderApp } from '../../test/renderApp'
import { page } from '../../test/servicesFixtures'
import { publicProfile } from '../../test/profileFixtures'
import type { CurrentUser } from '../../types/auth'
import type { Artist, FeedPost } from '../../types/phase10'
import { checkSelection } from './mediaChecks'

const LAZY = { timeout: 10_000 }

const post = (overrides: Partial<FeedPost> = {}): FeedPost => ({
  id: 'p1',
  title: 'Robe de mariée en wax',
  caption: 'Robe de mariée en wax, cousue main en trois semaines.',
  author: { slug: 'ama-couture', name: 'Ama Couture', title: 'Couturière', photo_url: null, region: 'Maritime', followed: false },
  profession: { id: 1, name: 'Couturier' },
  location_label: 'Lomé',
  media: [{ id: 'm1', media_type: 'IMAGE', url: '/media/robe.webp', thumbnail_url: null, width: 800, height: 600 }],
  likes_count: 2,
  saves_count: 0,
  comments_count: 0,
  liked: false,
  saved: false,
  is_mine: false,
  status: 'PUBLISHED',
  created_at: '2026-11-10T08:00:00Z',
  ...overrides,
})

const professional = makeUser({
  roles: [{ code: 'PROFESSIONAL', name: 'Professionnel', assignment_policy: 'SELF_SERVICE', granted_at: '2026-10-31T08:00:00Z' }],
})

function signedIn(user: CurrentUser, routes: Parameters<typeof fakeApi>[0] = {}) {
  withExistingSession()
  fakeApi({
    'POST /auth/refresh/': { status: 200, data: session(user) },
    '/messages/unread-count/': { status: 404 },
    '/notifications/unread-count/': { status: 404 },
    '/professions/categories/': { status: 200, data: [] },
    ...routes,
  })
}

describe('Fil des réalisations (accueil)', () => {
  it('montre les réalisations à un visiteur non connecté', async () => {
    fakeApi({
      '/professions/categories/': { status: 200, data: [{ id: 3, name: 'Couture', slug: 'couture', description: '', icon: '', profession_count: 4 }] },
      'GET /feed/': { status: 200, data: page([post()]) },
    })
    renderApp('/')
    expect(await screen.findByRole('article', { name: 'Robe de mariée en wax' }, LAZY)).toBeInTheDocument()
    expect(screen.getByText('Ama Couture')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'J’aime 2' })).toBeInTheDocument()
    await userEvent.setup().click(screen.getByRole('button', { name: 'Rechercher' }))
    expect(await screen.findByRole('button', { name: 'Couture' })).toBeInTheDocument()
  })

  it('renvoie un visiteur vers la connexion quand il veut aimer', async () => {
    fakeApi({ '/professions/categories/': { status: 200, data: [] }, 'GET /feed/': { status: 200, data: page([post()]) } })
    const user = userEvent.setup()
    const { router } = renderApp('/')
    await user.click(await screen.findByRole('button', { name: 'J’aime 2' }, LAZY))
    expect(router.state.location.pathname).toBe('/connexion')
    expect(requests.some((r) => r.method === 'POST' && r.url.includes('/like/'))).toBe(false)
  })

  it('enregistre un « j’aime » pour un membre connecté et affiche le nouveau total', async () => {
    signedIn(makeUser(), {
      'GET /feed/': { status: 200, data: page([post()]) },
      'POST /feed/posts/p1/like/': { status: 200, data: post({ liked: true, likes_count: 3 }) },
    })
    const user = userEvent.setup()
    renderApp('/')
    await user.click(await screen.findByRole('button', { name: 'J’aime 2' }, LAZY))
    expect(await screen.findByRole('button', { name: 'J’aime 3' })).toHaveAttribute('aria-pressed', 'true')
  })

  it('ouvre la conversation avec l’artisan', async () => {
    signedIn(makeUser(), {
      'GET /feed/': { status: 200, data: page([post()]) },
      'POST /feed/posts/p1/contact/': { status: 201, data: { conversation: 'c9' } },
      '/conversations/c9/': { status: 404 },
    })
    const user = userEvent.setup()
    const { router } = renderApp('/')
    await user.click(await screen.findByRole('button', { name: 'Écrire' }, LAZY))
    await waitFor(() => expect(router.state.location.pathname).toBe('/messages/c9'))
  })

  it('invite à publier quand le fil est vide', async () => {
    fakeApi({ '/professions/categories/': { status: 200, data: [] }, 'GET /feed/': { status: 200, data: page([]) } })
    renderApp('/')
    expect(await screen.findByText('Aucune réalisation pour le moment', {}, LAZY)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Publier ma réalisation' })).toHaveAttribute('href', '/publier')
  })

  it('n’offre pas « Écrire » sur ses propres réalisations', async () => {
    signedIn(professional, { 'GET /feed/': { status: 200, data: page([post({ is_mine: true })]) } })
    renderApp('/')
    await screen.findByRole('article', { name: 'Robe de mariée en wax' }, LAZY)
    expect(screen.queryByRole('button', { name: 'Écrire' })).not.toBeInTheDocument()
  })
})

describe('Publier', () => {
  it('explique aux non-professionnels comment faire', async () => {
    signedIn(makeUser())
    renderApp('/publier')
    expect(await screen.findByText(/Seuls les artisans et les professionnels peuvent publier/, {}, LAZY)).toBeInTheDocument()
  })

  it('envoie le texte et les photos au serveur', async () => {
    signedIn(professional, { 'POST /feed/posts/': { status: 201, data: post() }, 'GET /feed/mine/': { status: 200, data: page([post({ is_mine: true })]) } })
    const user = userEvent.setup()
    const { router } = renderApp('/publier')
    await screen.findByRole('heading', { level: 1, name: 'Publier une réalisation' }, LAZY)
    const photo = new File(['x'], 'robe.jpg', { type: 'image/jpeg' })
    await user.upload(screen.getByLabelText('Choisir des photos ou une vidéo'), photo)
    await user.type(screen.getByLabelText('Décrivez votre travail'), 'Robe en wax cousue main')
    await user.click(screen.getByRole('button', { name: 'Publier' }))
    await waitFor(() => expect(router.state.location.pathname).toBe('/mes-publications'))
    const sent = requests.find((r) => r.method === 'POST' && r.url === '/feed/posts/')
    expect(sent).toBeTruthy()
    const form = sent?.data as FormData
    expect(form.get('caption')).toBe('Robe en wax cousue main')
    expect(form.getAll('files')).toHaveLength(1)
  })

  it('demande une photo et un texte avant d’envoyer', async () => {
    signedIn(professional)
    const user = userEvent.setup()
    renderApp('/publier')
    await screen.findByRole('heading', { level: 1, name: 'Publier une réalisation' }, LAZY)
    await user.click(screen.getByRole('button', { name: 'Publier' }))
    expect(screen.getByText('Choisissez une photo ou une vidéo.')).toBeInTheDocument()
    expect(requests.some((r) => r.url === '/feed/posts/')).toBe(false)
  })

  it('affiche le refus du serveur quand le profil n’est pas publié', async () => {
    signedIn(professional, {
      'POST /feed/posts/': { status: 403, data: { code: 'profile_not_published', message: 'Publiez d’abord votre profil pour apparaître dans le fil.' } },
    })
    const user = userEvent.setup()
    renderApp('/publier')
    await screen.findByRole('heading', { level: 1, name: 'Publier une réalisation' }, LAZY)
    await user.upload(screen.getByLabelText('Choisir des photos ou une vidéo'), new File(['x'], 'a.jpg', { type: 'image/jpeg' }))
    await user.type(screen.getByLabelText('Décrivez votre travail'), 'Un beau mur en briques')
    await user.click(screen.getByRole('button', { name: 'Publier' }))
    expect(await screen.findByText(/Publiez d’abord votre profil/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Publier mon profil' })).toBeInTheDocument()
  })
})

describe('Contrôles avant envoi', () => {
  it('refuse de mélanger vidéo et photos, et trop de photos', async () => {
    const video = new File(['v'], 'a.mp4', { type: 'video/mp4' })
    const photo = (n: number) => new File(['p'], `${n}.jpg`, { type: 'image/jpeg' })
    expect(await checkSelection([video, photo(1)])).toMatch(/Pas les deux/)
    expect(await checkSelection(Array.from({ length: 7 }, (_, i) => photo(i)))).toMatch(/6 photos/)
    expect(await checkSelection([photo(1), photo(2)])).toBeNull()
  })
})

describe('Mes publications', () => {
  it('montre l’état de chaque publication', async () => {
    signedIn(professional, {
      'GET /feed/mine/': { status: 200, data: page([post({ is_mine: true, status: 'SUSPENDED' }), post({ id: 'p2', title: 'Mur en briques', is_mine: true })]) },
    })
    renderApp('/mes-publications')
    expect(await screen.findByText('Masquée par l’équipe', {}, LAZY)).toBeInTheDocument()
    expect(screen.getByText('Visible dans le fil')).toBeInTheDocument()
  })
})

const artist = (overrides: Partial<Artist> = {}): Artist => ({
  slug: 'ama-couture', name: 'Ama Couture', title: 'Couturière', bio: '', photo_url: null, region: 'Maritime',
  whatsapp: '+22890112233', followers: 4, following: 1, likes: 12, posts_count: 1, is_followed: false, is_me: false, ...overrides,
})

describe('Commentaires, abonnements et profil d’artisan', () => {
  it('ouvre les commentaires et en envoie un', async () => {
    signedIn(makeUser(), {
      'GET /feed/': { status: 200, data: page([post()]) },
      'GET /feed/posts/p1/comments/': { status: 200, data: page([{ id: 'c1', body: 'Magnifique', created_at: '2026-11-20T08:00:00Z', author_name: 'Kofi A.', is_author: false, can_delete: false }]) },
      'POST /feed/posts/p1/comments/': { status: 201, data: {} },
      'GET /feed/posts/p1/': { status: 200, data: post({ comments_count: 1 }) },
    })
    const user = userEvent.setup()
    renderApp('/')
    await user.click(await screen.findByRole('button', { name: 'Commentaires 0' }, LAZY))
    expect(await screen.findByText('Magnifique')).toBeInTheDocument()
    await user.type(screen.getByLabelText('Votre commentaire'), 'Bravo')
    await user.click(screen.getByRole('button', { name: 'Envoyer le commentaire' }))
    await waitFor(() => expect(requests.find((r) => r.method === 'POST' && r.url.endsWith('/comments/'))?.data).toEqual({ body: 'Bravo' }))
  })

  it('suit un artisan depuis le fil', async () => {
    signedIn(makeUser(), {
      'GET /feed/': { status: 200, data: page([post()]) },
      'POST /feed/artists/ama-couture/follow/': { status: 200, data: artist({ is_followed: true }) },
    })
    const user = userEvent.setup()
    renderApp('/')
    await user.click(await screen.findByRole('button', { name: 'Suivre Ama Couture' }, LAZY))
    await waitFor(() => expect(screen.queryByRole('button', { name: 'Suivre Ama Couture' })).not.toBeInTheDocument())
  })

  it('montre sur le profil la grille, les compteurs et le lien WhatsApp direct', async () => {
    fakeApi({
      'GET /profiles/ama-mensah/': { status: 200, data: publicProfile },
      'GET /feed/artists/ama-mensah/': { status: 200, data: artist() },
      'GET /feed/': { status: 200, data: page([post()]) },
    })
    renderApp('/professionnels/ama-mensah')
    expect(await screen.findByRole('link', { name: 'WhatsApp' }, LAZY)).toHaveAttribute('href', expect.stringContaining('https://wa.me/22890112233'))
    expect(screen.getByText('Abonnés')).toBeInTheDocument()
    expect(await screen.findByRole('link', { name: 'Robe de mariée en wax' })).toHaveAttribute('href', '/publications/p1?artiste=ama-mensah')
    expect(screen.queryByRole('link', { name: /Postuler à un emploi/ })).not.toBeInTheDocument()
  })

  it('propose à l’artisan, sur son propre profil, de postuler à un emploi', async () => {
    signedIn(professional, {
      'GET /profiles/ama-mensah/': { status: 200, data: publicProfile },
      'GET /feed/artists/ama-mensah/': { status: 200, data: artist({ is_me: true, whatsapp: '' }) },
      'GET /feed/': { status: 200, data: page([]) },
    })
    renderApp('/professionnels/ama-mensah')
    expect(await screen.findByRole('link', { name: /Postuler à un emploi/ }, LAZY)).toHaveAttribute('href', '/emplois')
    expect(screen.getByText(/Ajoutez votre numéro WhatsApp/)).toBeInTheDocument()
  })
})
