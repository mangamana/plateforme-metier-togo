import { zodResolver } from '@hookform/resolvers/zod'
import { useForm, type FieldValues, type UseFormProps } from 'react-hook-form'
import type { z } from 'zod'

/**
 * Formulaire React Hook Form validé par un schéma Zod.
 * Point d'entrée unique pour tous les formulaires de l'application.
 */
export function useZodForm<TValues extends FieldValues>(
  schema: z.ZodType<TValues, TValues>,
  options?: Omit<UseFormProps<TValues>, 'resolver'>,
) {
  return useForm<TValues>({ ...options, resolver: zodResolver(schema) })
}
