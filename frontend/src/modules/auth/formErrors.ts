import type { FieldValues, Path, UseFormSetError } from 'react-hook-form'
import { ApiError } from '../../services/api'

/**
 * Reporte les erreurs de validation du backend sur les champs du formulaire.
 * `fieldMap` traduit un nom de champ API vers un champ du formulaire (ex. phone_number → phone).
 * Retourne le message global à afficher (ou null si tout a été rattaché à un champ).
 */
export function applyApiErrors<T extends FieldValues>(
  error: unknown,
  setError: UseFormSetError<T>,
  fieldMap: Partial<Record<string, Path<T>>> = {},
  knownFields: readonly string[] = [],
): string | null {
  if (!(error instanceof ApiError)) return 'Une erreur inattendue est survenue.'
  if (error.code !== 'validation_error' || !error.fields) return error.message

  const unmatched: string[] = []
  for (const [apiField, messages] of Object.entries(error.fields)) {
    const message = Array.isArray(messages) ? messages.join(' ') : String(messages)
    const formField = fieldMap[apiField] ?? (knownFields.includes(apiField) ? (apiField as Path<T>) : undefined)
    if (formField) {
      setError(formField, { type: 'server', message })
    } else {
      unmatched.push(message)
    }
  }
  return unmatched.length ? unmatched.join(' ') : null
}
