import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { fakeApi, healthyBackend, healthyDatabase } from '../test/fakeApi'
import { renderLazyPage } from '../test/renderApp'

describe("Diagnostic de l'API", () => {
  it("n'envoie aucune requête avant le clic, puis affiche les réponses réelles", async () => {
    fakeApi({ '/health/': healthyBackend, '/health/db/': healthyDatabase })
    const user = userEvent.setup()
    await renderLazyPage('/diagnostic-api', "Diagnostic de l'API")

    expect(screen.queryByRole('list', { name: 'Résultats du diagnostic' })).toBeNull()
    await user.click(screen.getByRole('button', { name: 'Lancer le test' }))

    expect(await screen.findByText(/GET \/health\/ — HTTP 200/)).toBeInTheDocument()
    expect(screen.getByText(/GET \/health\/db\/ — HTTP 200/)).toBeInTheDocument()
    expect(screen.getAllByText('Opérationnel')).toHaveLength(2)
  })

  it('affiche « Indisponible » si le backend ne répond pas', async () => {
    fakeApi({ '/health/': { timeout: true }, '/health/db/': { network: true } })
    const user = userEvent.setup()
    await renderLazyPage('/diagnostic-api', "Diagnostic de l'API")

    await user.click(screen.getByRole('button', { name: 'Lancer le test' }))
    expect(await screen.findByText(/GET \/health\/ — HTTP aucune réponse/)).toBeInTheDocument()
    expect(screen.getAllByText('Indisponible')).toHaveLength(2)
    expect(screen.getByText('Le serveur met trop de temps à répondre.')).toBeInTheDocument()
  })
})
