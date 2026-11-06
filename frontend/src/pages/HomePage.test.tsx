import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { renderApp } from '../test/renderApp'

describe("Page d'accueil", () => {
  it('affiche le titre et le sous-titre principaux', () => {
    renderApp('/')
    expect(
      screen.getByRole('heading', { level: 1, name: "Le savoir-faire togolais mérite d'être vu." }),
    ).toBeInTheDocument()
    expect(
      screen.getByText('Trouvez un professionnel, développez vos compétences et découvrez de nouvelles opportunités.'),
    ).toBeInTheDocument()
  })

  it("présente la recherche comme non encore disponible (pas de fausse recherche)", () => {
    renderApp('/')
    const search = screen.getByRole('search', { name: 'Rechercher un professionnel' })
    expect(within(search).getByRole('button', { name: 'Rechercher' })).toBeDisabled()
    expect(within(search).getByText(/pas encore disponible/)).toBeInTheDocument()
    expect(within(search).getByPlaceholderText('Ville ou quartier')).toBeInTheDocument()
  })

  it('affiche les huit catégories clairement marquées comme démonstration', () => {
    renderApp('/')
    const section = screen.getByRole('region', { name: 'Des métiers dans tous les secteurs' })
    expect(within(section).getByText('Données de démonstration')).toBeInTheDocument()
    for (const name of [
      'Artisanat',
      'Agriculture',
      'Beauté',
      'Construction',
      'Réparation',
      'Restauration',
      'Transport',
      'Services numériques',
    ]) {
      expect(within(section).getByRole('heading', { name })).toBeInTheDocument()
    }
  })

  it('présente les trois avantages et invite les professionnels', () => {
    renderApp('/')
    for (const title of ['Trouver un professionnel', 'Apprendre un métier', 'Trouver une opportunité']) {
      expect(screen.getByRole('heading', { name: title })).toBeInTheDocument()
    }
    expect(screen.getByRole('link', { name: 'Créer mon profil professionnel' })).toHaveAttribute(
      'href',
      '/inscription',
    )
  })

  it("n'affiche aucune coordonnée de contact inventée", () => {
    renderApp('/')
    expect(screen.getByText('Les coordonnées de contact seront publiées prochainement.')).toBeInTheDocument()
    expect(document.querySelector('a[href^="mailto:"], a[href^="tel:"]')).toBeNull()
  })
})
