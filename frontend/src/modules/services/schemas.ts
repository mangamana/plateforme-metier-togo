import { z } from 'zod'

const optionalAmount = z
  .string()
  .trim()
  .refine((value) => value === '' || /^\d{1,10}$/.test(value), 'Saisissez un montant en chiffres, sans espaces.')

const today = () => new Date().toISOString().slice(0, 10)

export const requestSchema = z
  .object({
    title: z.string().trim().min(5, 'Le titre doit comporter au moins 5 caractères.').max(160, '160 caractères maximum.'),
    description: z.string().trim().min(10, 'Décrivez votre besoin (10 caractères minimum).').max(4000),
    category: z.string().min(1, 'Choisissez une catégorie.'),
    profession: z.string(),
    specialty: z.string(),
    location_text: z.string().trim().max(120, '120 caractères maximum.'),
    address_details: z.string().trim().max(255, '255 caractères maximum.'),
    budget_min: optionalAmount,
    budget_max: optionalAmount,
    desired_date: z.string().refine((value) => value === '' || value >= today(), 'La date ne peut pas être dans le passé.'),
    urgency: z.enum(['LOW', 'NORMAL', 'HIGH', 'URGENT']),
  })
  .refine((v) => v.budget_min === '' || v.budget_max === '' || Number(v.budget_min) <= Number(v.budget_max), {
    path: ['budget_max'],
    message: 'Le budget maximum doit être supérieur au minimum.',
  })

export type RequestFormValues = z.infer<typeof requestSchema>

export const proposalSchema = z.object({
  description: z.string().trim().min(10, 'Décrivez votre solution (10 caractères minimum).').max(3000),
  amount: z
    .string()
    .trim()
    .regex(/^[1-9]\d{0,9}$/, 'Saisissez un montant en FCFA supérieur à 0, en chiffres.'),
  delay_days: z
    .string()
    .trim()
    .regex(/^[1-9]\d{0,3}$/, 'Indiquez un délai en jours (au moins 1).'),
  available_from: z.string().refine((value) => value === '' || value >= today(), 'La date ne peut pas être dans le passé.'),
  conditions: z.string().trim().max(1500, '1500 caractères maximum.'),
  valid_until: z.string().refine((value) => value === '' || value >= today(), 'La date ne peut pas être dans le passé.'),
})

export type ProposalFormValues = z.infer<typeof proposalSchema>

export const reviewSchema = z.object({
  comment: z.string().trim().max(1500, '1500 caractères maximum.'),
})
