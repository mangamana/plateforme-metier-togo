import { ApiError } from '../services/api'

/** Message à afficher pour une erreur d'API (ou texte de repli). */
export function errorMessage(error: unknown, fallback = 'Une erreur est survenue. Réessayez.'): string {
  return error instanceof ApiError ? error.message : fallback
}
