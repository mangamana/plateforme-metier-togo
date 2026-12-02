import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { renderApp } from '../test/renderApp'

describe("Page d'accueil", () => {
  it('demande simplement ce que l’on veut faire, avec de grandes tuiles', () => {
    renderApp('/services')
    expect(screen.getByRole('heading', { level: 1, name: 'Bienvenue sur Artimets' })).toBeInTheDocument()
    expect(screen.getByText('Que voulez-vous faire aujourd’hui ?')).toBeInTheDocument()
    const links: Record<string, string> = {
      'Trouver un artisan': '/explorer',
      'Chercher du travail': '/emplois',
      'Apprendre un métier': '/formations',
      'Acheter, vendre ou louer': '/marketplace',
    }
    const tiles = within(screen.getByRole('region', { name: 'Bienvenue sur Artimets' }))
    for (const [title, href] of Object.entries(links)) {
      expect(tiles.getByRole('link', { name: new RegExp(title) })).toHaveAttribute('href', href)
    }
  })

  it('propose une aide en mots simples et le réglage de la taille du texte', () => {
    renderApp('/services')
    expect(screen.getByRole('link', { name: /Besoin d’aide/ })).toHaveAttribute('href', '/aide')
    expect(screen.getByRole('button', { name: /Taille du texte/ })).toBeInTheDocument()
  })

  it('affiche les huit catégories clairement marquées comme démonstration', () => {
    renderApp('/services')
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
    renderApp('/services')
    for (const title of ['Trouver un professionnel', 'Apprendre un métier', 'Trouver une opportunité']) {
      expect(screen.getByRole('heading', { name: title })).toBeInTheDocument()
    }
    expect(screen.getByRole('link', { name: 'Créer mon profil professionnel' })).toHaveAttribute(
      'href',
      '/inscription',
    )
  })

  it("n'affiche aucune coordonnée de contact inventée", () => {
    renderApp('/services')
    expect(screen.getByText('Les coordonnées de contact seront publiées prochainement.')).toBeInTheDocument()
    expect(document.querySelector('a[href^="mailto:"], a[href^="tel:"]')).toBeNull()
  })
})

describe('Page d’aide', () => {
  it('explique les étapes de base et répond aux questions fréquentes', async () => {
    renderApp('/aide')
    expect(await screen.findByRole('heading', { level: 1, name: 'Comment ça marche ?' }, { timeout: 10_000 })).toBeInTheDocument()
    expect(screen.getAllByRole('listitem').length).toBeGreaterThan(4)
    expect(screen.getByText('Je n’arrive pas à lire : comment agrandir le texte ?')).toBeInTheDocument()
  })
})
