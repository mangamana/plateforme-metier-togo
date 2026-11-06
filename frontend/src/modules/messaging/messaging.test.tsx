import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { makeUser, session, withExistingSession } from '../../test/authFixtures'
import { fakeApi, requests } from '../../test/fakeApi'
import { makeConversation, makeMessage, makeNotification, page } from '../../test/servicesFixtures'
import { renderApp } from '../../test/renderApp'

const LAZY = { timeout: 10_000 }
const CONVERSATION_ID = '33333333-3333-4333-8333-333333333333'

function signedIn(routes: Parameters<typeof fakeApi>[0] = {}) {
  withExistingSession()
  fakeApi({
    'POST /auth/refresh/': { status: 200, data: session(makeUser()) },
    'GET /messages/unread-count/': { status: 200, data: { count: 0 } },
    'GET /notifications/unread-count/': { status: 200, data: { count: 0 } },
    ...routes,
  })
}

describe('Messagerie', () => {
  it('redirige un visiteur vers la connexion', async () => {
    fakeApi({})
    const { router } = renderApp('/messages')
    expect(await screen.findByRole('heading', { level: 1, name: 'Connexion' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/connexion')
  })

  it('affiche la liste des conversations avec le compteur de messages non lus', async () => {
    signedIn({ 'GET /conversations/': { status: 200, data: page([makeConversation()]) } })
    renderApp('/messages')
    expect(await screen.findByRole('heading', { level: 1, name: 'Messages' }, LAZY)).toBeInTheDocument()
    const item = await screen.findByRole('link', { name: /Akouvi K\./ })
    expect(within(item).getByLabelText('2 messages non lus')).toBeInTheDocument()
    expect(item).toHaveAttribute('href', `/messages/${CONVERSATION_ID}`)
  })

  it('affiche un état vide sans conversation', async () => {
    signedIn({ 'GET /conversations/': { status: 200, data: page([]) } })
    renderApp('/messages')
    expect(await screen.findByText('Aucune conversation', {}, LAZY)).toBeInTheDocument()
  })

  it('lit l’historique, marque comme lu et envoie un message', async () => {
    let sent: unknown = null
    signedIn({
      [`GET /conversations/${CONVERSATION_ID}/`]: { status: 200, data: makeConversation() },
      [`GET /conversations/${CONVERSATION_ID}/messages/`]: () => ({
        status: 200,
        data: {
          has_more: false,
          results: [
            makeMessage(),
            ...(sent ? [makeMessage({ id: 'm2', body: 'Parfait, merci !', is_mine: true })] : []),
          ],
        },
      }),
      [`POST /conversations/${CONVERSATION_ID}/read/`]: { status: 204 },
      [`POST /conversations/${CONVERSATION_ID}/messages/`]: (request) => {
        sent = request.data
        return { status: 201, data: makeMessage({ id: 'm2', body: 'Parfait, merci !', is_mine: true }) }
      },
    })
    const user = userEvent.setup()
    renderApp(`/messages/${CONVERSATION_ID}`)

    expect(await screen.findByText('Bonjour, je suis disponible.', {}, LAZY)).toBeInTheDocument()
    await waitFor(() => expect(requests.some((r) => r.method === 'POST' && r.url.endsWith('/read/'))).toBe(true))

    await user.type(screen.getByLabelText('Votre message'), 'Parfait, merci !')
    await user.click(screen.getByRole('button', { name: 'Envoyer le message' }))
    await waitFor(() => expect(sent).toEqual({ body: 'Parfait, merci !' }))
    expect(await screen.findByText('Parfait, merci !')).toBeInTheDocument()
    expect(screen.getByLabelText('Votre message')).toHaveValue('')
  })

  it('désactive l’envoi des messages vides', async () => {
    signedIn({
      [`GET /conversations/${CONVERSATION_ID}/`]: { status: 200, data: makeConversation() },
      [`GET /conversations/${CONVERSATION_ID}/messages/`]: { status: 200, data: { has_more: false, results: [] } },
    })
    renderApp(`/messages/${CONVERSATION_ID}`)
    expect(await screen.findByText('Aucun message. Écrivez le premier !', {}, LAZY)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Envoyer le message' })).toBeDisabled()
  })

  it('bloque la saisie quand l’utilisateur est bloqué', async () => {
    signedIn({
      [`GET /conversations/${CONVERSATION_ID}/`]: { status: 200, data: makeConversation({ can_send: false, blocked_by_me: true }) },
      [`GET /conversations/${CONVERSATION_ID}/messages/`]: { status: 200, data: { has_more: false, results: [makeMessage()] } },
    })
    renderApp(`/messages/${CONVERSATION_ID}`)
    expect(await screen.findByText(/Vous ne pouvez plus écrire/, {}, LAZY)).toBeInTheDocument()
    expect(screen.queryByLabelText('Votre message')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Débloquer cet utilisateur' })).toBeInTheDocument()
  })

  it('renvoie une erreur claire pour une conversation d’un tiers (404)', async () => {
    signedIn({})
    renderApp(`/messages/${CONVERSATION_ID}`)
    expect(await screen.findByRole('alert', {}, LAZY)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Retour aux messages' })).toBeInTheDocument()
  })
})

describe('Notifications', () => {
  it('affiche les compteurs non lus dans l’en-tête', async () => {
    signedIn({
      'GET /messages/unread-count/': { status: 200, data: { count: 3 } },
      'GET /notifications/unread-count/': { status: 200, data: { count: 5 } },
    })
    renderApp('/mon-espace')
    expect(await screen.findByRole('link', { name: 'Messages (3 non lus)' }, LAZY)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Notifications (5 non lus)' })).toBeInTheDocument()
  })

  it('liste les notifications, marque comme lue et redirige vers la cible', async () => {
    let read = false
    signedIn({
      'GET /notifications/': () => ({
        status: 200,
        data: page([makeNotification({ is_read: read, read_at: read ? '2026-10-31T11:00:00Z' : null })]),
      }),
      'POST /notifications/1/read/': () => {
        read = true
        return { status: 200, data: makeNotification({ is_read: true }) }
      },
      'GET /notifications/preferences/': {
        status: 200,
        data: {
          channels_available: { in_app: true, sms: false, email: false },
          preferences: [{ type: 'PROPOSAL_RECEIVED', label: 'Nouvelle proposition', in_app: true, sms: false, email: false }],
        },
      },
    })
    const user = userEvent.setup()
    const { router } = renderApp('/notifications')

    const button = await screen.findByRole('button', { name: /Nouvelle proposition reçue/ }, LAZY)
    expect(within(button).getByText('(non lue)')).toBeInTheDocument()
    await user.click(button)
    await waitFor(() => expect(read).toBe(true))
    await waitFor(() => expect(router.state.location.pathname).toBe('/mes-demandes/11111111-1111-4111-8111-111111111111'))
  })

  it('marque tout comme lu et n’annonce pas de SMS ou d’e-mail inexistants', async () => {
    let all = false
    signedIn({
      'GET /notifications/': { status: 200, data: page([makeNotification()]) },
      'POST /notifications/read-all/': () => {
        all = true
        return { status: 200, data: { updated: 1 } }
      },
      'GET /notifications/preferences/': {
        status: 200,
        data: {
          channels_available: { in_app: true, sms: false, email: false },
          preferences: [{ type: 'PROPOSAL_RECEIVED', label: 'Nouvelle proposition', in_app: true, sms: false, email: false }],
        },
      },
    })
    const user = userEvent.setup()
    renderApp('/notifications')
    await user.click(await screen.findByRole('button', { name: 'Tout marquer comme lu' }, LAZY))
    await waitFor(() => expect(all).toBe(true))
    expect(await screen.findByText(/disponibles dans l’application uniquement/)).toBeInTheDocument()
    expect(screen.queryByLabelText(/SMS/)).not.toBeInTheDocument()
  })

  it('affiche un état vide', async () => {
    signedIn({
      'GET /notifications/': { status: 200, data: page([]) },
      'GET /notifications/preferences/': { status: 200, data: { channels_available: { in_app: true, sms: false, email: false }, preferences: [] } },
    })
    renderApp('/notifications')
    expect(await screen.findByText('Aucune notification', {}, LAZY)).toBeInTheDocument()
  })
})
