import { ApiError } from '../services/api'

/** Message à afficher pour une erreur d'API (ou texte de repli). */
export function errorMessage(error: unknown, fallback = 'Un problème est survenu. Réessayez dans un instant.'): string {
  return error instanceof ApiError ? error.message : fallback
}
