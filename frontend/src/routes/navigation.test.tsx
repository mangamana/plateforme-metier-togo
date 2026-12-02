import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { fakeApi, healthyBackend, healthyDatabase } from '../test/fakeApi'
import { renderApp } from '../test/renderApp'

describe('Navigation', () => {
  it('la barre principale mène au catalogue des formations puis aux pages à venir', async () => {
    fakeApi({
      '/trainings/': { status: 200, data: { count: 0, next: null, previous: null, results: [] } },
      '/trainings/categories/': { status: 200, data: [] },
    })
    const user = userEvent.setup()
    const { router } = renderApp('/services')
    const mainNav = screen.getByRole('navigation', { name: 'Navigation principale' })

    await user.click(within(mainNav).getByRole('link', { name: 'Apprendre' }))
    // Page chargée à la demande : le catalogue est réel (plus de page « bientôt disponible »).
    expect(await screen.findByRole('heading', { level: 1, name: 'Formations' }, { timeout: 10_000 })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/formations')
    expect(screen.queryByText('Bientôt disponible')).not.toBeInTheDocument()

    await user.click(within(mainNav).getByRole('link', { name: 'Trouver un artisan' }))
    expect(screen.getByRole('heading', { level: 1, name: 'Explorer les métiers' })).toBeInTheDocument()
  })

  it('la navigation mobile comporte les cinq entrées prévues', () => {
    renderApp('/services')
    const mobileNav = screen.getByRole('navigation', { name: 'Navigation mobile' })
    const labels = within(mobileNav)
      .getAllByRole('link')
      .map((link) => link.textContent)
    expect(labels).toEqual(['Accueil', 'Services', 'Publier', 'Messages', 'Profil'])
  })

  it("le pied de page mène à l'état du système", async () => {
    fakeApi({ '/health/': healthyBackend, '/health/db/': healthyDatabase })
    const user = userEvent.setup()
    renderApp('/services')
    await user.click(screen.getByRole('link', { name: 'État du système' }))
    // Page chargée à la demande : le premier import peut dépasser le délai par défaut d'une seconde.
    expect(
      await screen.findByRole('heading', { level: 1, name: 'État du système' }, { timeout: 10_000 }),
    ).toBeInTheDocument()
  })

  it('aucun lien interne ne mène à une page 404', () => {
    renderApp('/services')
    const internalLinks = Array.from(document.querySelectorAll<HTMLAnchorElement>('a[href^="/"]'))
    expect(internalLinks.length).toBeGreaterThan(5)
    for (const link of internalLinks) {
      const { unmount } = renderApp(link.getAttribute('href')!)
      expect(screen.queryByText('Page introuvable')).toBeNull()
      unmount()
    }
  })
})

describe('Page 404', () => {
  it('affiche une page introuvable pour une adresse inconnue', () => {
    renderApp('/adresse-inexistante')
    expect(screen.getByRole('heading', { level: 1, name: 'Page introuvable' })).toBeInTheDocument()
    expect(screen.getByText('/adresse-inexistante')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: "Retour à l'accueil" })).toHaveAttribute('href', '/')
  })
})
