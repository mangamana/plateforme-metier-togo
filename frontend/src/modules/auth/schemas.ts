/**
 * Schémas de validation des formulaires (messages en français).
 * Ils guident l'utilisateur ; le backend refait toujours toutes les vérifications.
 */
import { z } from 'zod'

export const PASSWORD_MIN_LENGTH = 8
export const PASSWORD_HINT = `${PASSWORD_MIN_LENGTH} caractères minimum, pas uniquement des chiffres, pas trop courant.`

const name = (label: string) =>
  z.string().trim().min(1, `${label} est obligatoire.`).max(80, '80 caractères maximum.')

const nationalNumber = z
  .string()
  .trim()
  .min(1, 'Le numéro de téléphone est obligatoire.')
  .refine((value) => /^[\d\s.\-()]+$/.test(value), 'Utilisez uniquement des chiffres.')
  .refine((value) => value.replace(/\D/g, '').length >= 6, 'Numéro trop court.')
  .refine((value) => value.replace(/\D/g, '').length <= 12, 'Numéro trop long.')

const newPassword = z
  .string()
  .min(PASSWORD_MIN_LENGTH, `Le mot de passe doit contenir au moins ${PASSWORD_MIN_LENGTH} caractères.`)
  .max(128, '128 caractères maximum.')
  .refine((value) => !/^\d+$/.test(value), 'Le mot de passe ne peut pas contenir uniquement des chiffres.')

const optionalEmail = z
  .string()
  .trim()
  .max(254)
  .refine((value) => value === '' || z.email().safeParse(value).success, 'Adresse e-mail invalide.')

export const otpCodeSchema = z.string().trim().regex(/^\d{6}$/, 'Le code doit comporter 6 chiffres.')

export const loginSchema = z.object({
  country: z.string(),
  phone: nationalNumber,
  password: z.string().min(1, 'Le mot de passe est obligatoire.'),
})
export type LoginValues = z.infer<typeof loginSchema>

export const registerSchema = z
  .object({
    first_name: name('Le prénom'),
    last_name: name('Le nom'),
    country: z.string(),
    phone: nationalNumber,
    email: optionalEmail,
    password: newPassword,
    password_confirmation: z.string().min(1, 'Confirmez le mot de passe.'),
    accept_terms: z.boolean().refine((value) => value, "Vous devez accepter les conditions d'utilisation."),
  })
  .refine((values) => values.password === values.password_confirmation, {
    path: ['password_confirmation'],
    message: 'Les mots de passe ne correspondent pas.',
  })
export type RegisterValues = z.infer<typeof registerSchema>

export const forgotPasswordSchema = z.object({ country: z.string(), phone: nationalNumber })
export type ForgotPasswordValues = z.infer<typeof forgotPasswordSchema>

export const resetPasswordSchema = z
  .object({
    country: z.string(),
    phone: nationalNumber,
    code: otpCodeSchema,
    new_password: newPassword,
    new_password_confirmation: z.string().min(1, 'Confirmez le mot de passe.'),
  })
  .refine((values) => values.new_password === values.new_password_confirmation, {
    path: ['new_password_confirmation'],
    message: 'Les mots de passe ne correspondent pas.',
  })
export type ResetPasswordValues = z.infer<typeof resetPasswordSchema>

export const otpSchema = z.object({ code: otpCodeSchema })
export type OtpValues = z.infer<typeof otpSchema>

export const profileSchema = z.object({
  first_name: name('Le prénom'),
  last_name: name('Le nom'),
  display_name: z.string().trim().max(80, '80 caractères maximum.'),
  email: optionalEmail,
})
export type ProfileValues = z.infer<typeof profileSchema>

export const changePasswordSchema = z
  .object({
    current_password: z.string().min(1, 'Le mot de passe actuel est obligatoire.'),
    new_password: newPassword,
    new_password_confirmation: z.string().min(1, 'Confirmez le mot de passe.'),
  })
  .refine((values) => values.new_password === values.new_password_confirmation, {
    path: ['new_password_confirmation'],
    message: 'Les mots de passe ne correspondent pas.',
  })
export type ChangePasswordValues = z.infer<typeof changePasswordSchema>
