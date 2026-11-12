import '@testing-library/jest-dom/vitest'
import { cleanup, configure } from '@testing-library/react'
import { afterEach, vi } from 'vitest'

// Les fichiers de tests s'exécutent en parallèle : 1 s (valeur par défaut) est trop court
// pour les parcours complets (saisie, appels simulés, redirections, chargement à la demande des pages) sur une machine chargée.
configure({ asyncUtilTimeout: 10_000 })

// jsdom n'implémente pas le défilement : on le neutralise pour les tests.
window.scrollTo = vi.fn() as unknown as typeof window.scrollTo
Element.prototype.scrollIntoView = vi.fn()

afterEach(() => {
  cleanup()
})
