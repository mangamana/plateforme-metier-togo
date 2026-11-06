import '@testing-library/jest-dom/vitest'
import { cleanup, configure } from '@testing-library/react'
import { afterEach, vi } from 'vitest'

// Les fichiers de tests s'exécutent en parallèle : 1 s (valeur par défaut) est trop court
// pour les parcours complets (saisie, appels simulés, redirections) sur une machine chargée.
configure({ asyncUtilTimeout: 3000 })

// jsdom n'implémente pas le défilement : on le neutralise pour les tests.
window.scrollTo = vi.fn() as unknown as typeof window.scrollTo
Element.prototype.scrollIntoView = vi.fn()

afterEach(() => {
  cleanup()
})
