import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { makeUser, session } from '../../../test/authFixtures'
import { fakeApi, requests } from '../../../test/fakeApi'
import { renderApp } from '../../../test/renderApp'

type User = ReturnType<typeof userEvent.setup>

async function fillForm(user: User, overrides: Partial<Record<string, string>> = {}) {
  const values = {
    Prénom: 'Kossi',
    Nom: 'Agbeko',
    'Numéro de téléphone': '91 23 45 67',
    'Mot de passe': 'Mot-de-passe-2026',
    'Confirmation du mot de passe': 'Mot-de-passe-2026',
    ...overrides,
  }
  for (const [label, value] of Object.entries(values)) {
    if (value) await user.type(screen.getByLabelText(label), value)
  }
}

describe('Inscription', () => {
  it('affiche tous les champs demandés', () => {
    renderApp('/inscription')
    for (const label of ['Prénom', 'Nom', 'Numéro de téléphone', 'Mot de passe', 'Confirmation du mot de passe']) {
      expect(screen.getByLabelText(label)).toBeInTheDocument()
    }
    expect(screen.getByLabelText(/Adresse e-mail/)).toBeInTheDocument()
    expect(screen.getByLabelText('Indicatif pays')).toHaveValue('TG')
    expect(screen.getByRole('checkbox')).not.toBeChecked()
    expect(screen.getAllByRole('link', { name: 'Se connecter' })[0]).toHaveAttribute('href', '/connexion')
  })

  it('affiche des messages de validation compréhensibles', async () => {
    fakeApi({})
    const user = userEvent.setup()
    renderApp('/inscription')
    await fillForm(user, { 'Confirmation du mot de passe': 'Autre-chose-2026', 'Mot de passe': '12345678' })
    await user.type(screen.getByLabelText(/Adresse e-mail/), 'pas-un-email')
    await user.click(screen.getByRole('button', { name: 'Créer mon compte' }))

    expect(await screen.findByText('Les mots de passe ne correspondent pas.')).toBeInTheDocument()
    expect(screen.getByText('Le mot de passe ne peut pas contenir uniquement des chiffres.')).toBeInTheDocument()
    expect(screen.getByText('Adresse e-mail invalide.')).toBeInTheDocument()
    expect(screen.getByText("Vous devez accepter les conditions d'utilisation.")).toBeInTheDocument()
    expect(requests.filter((r) => r.url !== '/public-settings/')).toHaveLength(0) // le bandeau public est indépendant du formulaire
  })

  it('crée le compte puis ouvre la vérification avec le mode de développement signalé', async () => {
    const unverified = makeUser({ first_name: 'Kossi', phone_verified: false, phone_number: '+22891234567' })
    fakeApi({
      'POST /auth/register/': {
        status: 201,
        data: {
          ...session(unverified),
          otp: {
            phone_number_masked: '+228••••4567',
            expires_in: 300,
            resend_available_in: 60,
            delivery: 'simulated',
            dev_code: '482913',
          },
        },
      },
      'GET /auth/phone/status/': {
        status: 200,
        data: { phone_verified: false, phone_number_masked: '+228••••4567', resend_available_in: 60, has_active_code: true },
      },
    })
    const user = userEvent.setup()
    const { router } = renderApp('/inscription')
    await fillForm(user)
    await user.click(screen.getByRole('checkbox'))
    await user.click(screen.getByRole('button', { name: 'Créer mon compte' }))

    expect(await screen.findByRole('heading', { name: 'Vérifiez votre numéro' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/verification-telephone')
    expect(screen.getByText("Mode développement — aucun SMS n'a été envoyé")).toBeInTheDocument()
    expect(screen.getByText('482913')).toBeInTheDocument()

    const payload = requests.find((r) => r.url === '/auth/register/')?.data
    expect(payload).toMatchObject({
      first_name: 'Kossi',
      last_name: 'Agbeko',
      phone_number: '+22891234567',
      email: null,
      accept_terms: true,
    })
  })

  it('rattache les erreurs du serveur aux champs concernés', async () => {
    fakeApi({
      'POST /auth/register/': {
        status: 400,
        data: {
          code: 'validation_error',
          message: 'Certains champs sont invalides.',
          fields: { phone_number: ['Un compte existe déjà avec ce numéro.'] },
        },
      },
    })
    const user = userEvent.setup()
    renderApp('/inscription')
    await fillForm(user)
    await user.click(screen.getByRole('checkbox'))
    await user.click(screen.getByRole('button', { name: 'Créer mon compte' }))

    expect(await screen.findByText('Un compte existe déjà avec ce numéro.')).toBeInTheDocument()
    expect(screen.getByLabelText('Numéro de téléphone')).toHaveAttribute('aria-invalid', 'true')
  })
})
