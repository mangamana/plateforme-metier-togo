import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { fakeApi, healthyBackend, healthyDatabase } from '../test/fakeApi'
import { renderLazyPage } from '../test/renderApp'

function card(name: string) {
  return screen.getByRole('region', { name })
}

describe('État du système', () => {
  it('affiche « Vérification… » tant que le serveur n’a pas répondu', async () => {
    fakeApi({ '/health/': { pending: true }, '/health/db/': { pending: true } })
    await renderLazyPage('/statut', 'État du système')

    expect(within(card('Backend (API)')).getByText('Vérification…')).toBeInTheDocument()
    expect(within(card('Base de données')).getByText('Vérification…')).toBeInTheDocument()
  })

  it('affiche les états réels renvoyés par le serveur', async () => {
    fakeApi({ '/health/': healthyBackend, '/health/db/': healthyDatabase })
    await renderLazyPage('/statut', 'État du système')

    expect(await within(card('Backend (API)')).findByText('Opérationnel')).toBeInTheDocument()
    expect(await within(card('Base de données')).findByText('Opérationnel')).toBeInTheDocument()
    expect(within(card('Base de données')).getByText('3.2 ms')).toBeInTheDocument()
    expect(within(card('Frontend')).getByText('Opérationnel')).toBeInTheDocument()
  })

  it("n'affiche jamais « Opérationnel » quand le backend est injoignable", async () => {
    fakeApi({ '/health/': { network: true }, '/health/db/': { network: true } })
    await renderLazyPage('/statut', 'État du système')

    expect(await within(card('Backend (API)')).findByText('Indisponible')).toBeInTheDocument()
    expect(await within(card('Base de données')).findByText('Indisponible')).toBeInTheDocument()
    expect(within(card('Backend (API)')).queryByText('Opérationnel')).toBeNull()
    expect(screen.getByText(/Impossible de joindre le serveur/)).toBeInTheDocument()
    expect(screen.getByText(/l'état de la base ne peut pas être vérifié/)).toBeInTheDocument()
  })

  it('signale une base de données en erreur (503) même si le backend répond', async () => {
    fakeApi({
      '/health/': healthyBackend,
      '/health/db/': { status: 503, data: { status: 'error', database: 'unreachable' } },
    })
    await renderLazyPage('/statut', 'État du système')

    expect(await within(card('Backend (API)')).findByText('Opérationnel')).toBeInTheDocument()
    expect(await within(card('Base de données')).findByText('En erreur')).toBeInTheDocument()
    expect(screen.getByText("Le backend répond mais n'arrive pas à joindre la base de données.")).toBeInTheDocument()
  })

  it('le bouton Actualiser relance réellement les vérifications', async () => {
    fakeApi({ '/health/': { network: true }, '/health/db/': { network: true } })
    const user = userEvent.setup()
    await renderLazyPage('/statut', 'État du système')
    expect(await within(card('Backend (API)')).findByText('Indisponible')).toBeInTheDocument()

    fakeApi({ '/health/': healthyBackend, '/health/db/': healthyDatabase })
    await user.click(screen.getByRole('button', { name: 'Actualiser' }))
    expect(await within(card('Backend (API)')).findByText('Opérationnel')).toBeInTheDocument()
  })
})
