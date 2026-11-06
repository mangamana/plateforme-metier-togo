import { z } from 'zod'

/** Schéma prêt pour la recherche de la phase 3 (métier/mot-clé + localisation). */
export const searchSchema = z.object({
  query: z.string().trim().max(100, '100 caractères maximum.'),
  location: z.string().trim().max(100, '100 caractères maximum.'),
})

export type SearchValues = z.infer<typeof searchSchema>
