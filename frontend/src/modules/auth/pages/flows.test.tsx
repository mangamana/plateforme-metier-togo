import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { ROLES, makeUser, session, withExistingSession } from '../../../test/authFixtures'
import { fakeApi, requests } from '../../../test/fakeApi'
import { renderApp } from '../../../test/renderApp'

describe('Mot de passe oublié', () => {
  it('demande un code puis définit un nouveau mot de passe', async () => {
    fakeApi({
      'POST /auth/password-reset/request/': {
        status: 200,
        data: {
          detail: 'Si un compte est associé à ce numéro, un code de réinitialisation a été envoyé.',
          phone_number_masked: '+228••••3456',
          expires_in: 300,
          resend_available_in: 60,
          delivery: 'simulated',
        },
      },
      'POST /auth/password-reset/confirm/': { status: 200, data: { detail: 'ok' } },
    })
    const user = userEvent.setup()
    const { router } = renderApp('/mot-de-passe-oublie')

    await user.type(screen.getByLabelText('Numéro de téléphone'), '90 12 34 56')
    await user.click(screen.getByRole('button', { name: 'Recevoir un code' }))

    expect(await screen.findByRole('heading', { name: 'Nouveau mot de passe' })).toBeInTheDocument()
    expect(screen.getByText(/Si un compte est associé à ce numéro/)).toBeInTheDocument()
    expect(screen.getByLabelText('Numéro de téléphone')).toHaveValue('90 12 34 56')

    await user.type(screen.getByLabelText('Code reçu par SMS'), '123456')
    await user.type(screen.getByLabelText('Nouveau mot de passe'), 'Nouveau-secret-2026')
    await user.type(screen.getByLabelText('Confirmation du mot de passe'), 'Nouveau-secret-2026')
    await user.click(screen.getByRole('button', { name: 'Changer mon mot de passe' }))

    expect(await screen.findByText(/Votre mot de passe a été réinitialisé/)).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/connexion')
    expect(requests.find((r) => r.url === '/auth/password-reset/confirm/')?.data).toEqual({
      phone_number: '+22890123456',
      code: '123456',
      new_password: 'Nouveau-secret-2026',
      new_password_confirmation: 'Nouveau-secret-2026',
    })
  })
})

describe('Administration des demandes de rôle', () => {
  it('permet à un administrateur d’approuver une demande', async () => {
    withExistingSession()
    const admin = makeUser({ is_platform_admin: true, first_name: 'Admin' })
    let pending = [
      {
        id: 'req-1',
        user: { id: 'u2', first_name: 'Kofi', last_name: 'Ata', phone_number: '+22891234567', phone_verified: true },
        requested_role: ROLES[2],
        status: 'PENDING',
        reason: 'Entreprise de BTP à Lomé',
        review_note: '',
        auto_approved: false,
        reviewed_at: null,
        created_at: '2026-10-31T09:00:00Z',
      },
    ]
    fakeApi({
      'POST /auth/refresh/': { status: 200, data: session(admin) },
      'GET /auth/role-requests/': () => ({
        status: 200,
        data: { count: pending.length, next: null, previous: null, results: pending },
      }),
      'POST /auth/role-requests/req-1/approve/': () => {
        pending = []
        return { status: 200, data: { id: 'req-1', status: 'APPROVED' } }
      },
    })
    const user = userEvent.setup()
    renderApp('/mon-espace/administration/demandes-de-role')

    expect(await screen.findByText('Kofi Ata — Entreprise / recruteur')).toBeInTheDocument()
    expect(screen.getByText('Entreprise de BTP à Lomé')).toBeInTheDocument()
    // Le refus exige un motif.
    expect(screen.getByRole('button', { name: 'Refuser' })).toBeDisabled()

    await user.click(screen.getByRole('button', { name: 'Approuver' }))
    expect(await screen.findByText('Aucune demande en attente.')).toBeInTheDocument()
  })
})
