import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { makeUser, session, withExistingSession } from '../../../test/authFixtures'
import { fakeApi } from '../../../test/fakeApi'
import { renderApp } from '../../../test/renderApp'

const unverified = makeUser({ phone_verified: false })

function routes(verifyReply: Parameters<typeof fakeApi>[0][string]) {
  return {
    'POST /auth/refresh/': { status: 200, data: session(unverified) },
    'GET /auth/phone/status/': {
      status: 200,
      data: { phone_verified: false, phone_number_masked: '+228••••3456', resend_available_in: 0, has_active_code: false },
    },
    'POST /auth/phone/send-otp/': {
      status: 200,
      data: { phone_number_masked: '+228••••3456', expires_in: 300, resend_available_in: 60, delivery: 'simulated' },
    },
    'POST /auth/phone/verify-otp/': verifyReply,
  }
}

describe('Vérification du téléphone', () => {
  it('envoie un code, démarre le compte à rebours et valide le numéro', async () => {
    withExistingSession()
    fakeApi(routes({ status: 200, data: makeUser({ phone_verified: true }) }))
    const user = userEvent.setup()
    renderApp('/verification-telephone')

    await user.click(await screen.findByRole('button', { name: 'Recevoir un code' }))
    expect(await screen.findByText(/Vous pourrez demander un nouveau code dans/)).toBeInTheDocument()
    expect(screen.getByText(/Ce code expire dans 5 min/)).toBeInTheDocument()
    expect(screen.getByText(/L'affichage du code de test est désactivé/)).toBeInTheDocument()

    await user.type(screen.getByLabelText('Code de vérification'), '123456')
    await user.click(screen.getByRole('button', { name: 'Valider le code' }))

    expect(await screen.findByRole('heading', { name: 'Numéro vérifié' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Accéder à mon espace' })).toHaveAttribute('href', '/mon-espace')
  })

  it('refuse un code mal formé sans appeler le serveur', async () => {
    withExistingSession()
    fakeApi(routes({ status: 200, data: unverified }))
    const user = userEvent.setup()
    renderApp('/verification-telephone')
    await user.type(await screen.findByLabelText('Code de vérification'), '12a')
    await user.click(screen.getByRole('button', { name: 'Valider le code' }))
    expect(await screen.findByText('Le code doit comporter 6 chiffres.')).toBeInTheDocument()
  })

  it('affiche les erreurs du serveur (code incorrect, tentatives restantes)', async () => {
    withExistingSession()
    fakeApi(
      routes({ status: 400, data: { code: 'otp_invalid', message: 'Code incorrect. Il vous reste 4 tentatives.' } }),
    )
    const user = userEvent.setup()
    renderApp('/verification-telephone')
    await user.type(await screen.findByLabelText('Code de vérification'), '000000')
    await user.click(screen.getByRole('button', { name: 'Valider le code' }))
    expect(await screen.findByText('Code incorrect. Il vous reste 4 tentatives.')).toBeInTheDocument()
    expect(screen.getByLabelText('Code de vérification')).toHaveAttribute('aria-invalid', 'true')
  })
})
