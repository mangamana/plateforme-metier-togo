import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { Button } from '../../../components/ui/Button'
import { Field, FormAlert, PasswordInput, TextInput } from '../../../components/ui/Form'
import { useZodForm } from '../../../hooks/useZodForm'
import { paths } from '../../../routes/paths'
import { AuthCard } from '../components/AuthCard'
import { PhoneField } from '../components/PhoneField'
import { applyApiErrors } from '../formErrors'
import { DEFAULT_COUNTRY, toInternational } from '../phone'
import { PASSWORD_HINT, registerSchema, type RegisterValues } from '../schemas'
import { useAuth } from '../useAuth'
import type { PhoneVerificationState } from './PhoneVerificationPage'

const FIELDS = ['first_name', 'last_name', 'email', 'password', 'password_confirmation', 'accept_terms'] as const

export function RegisterPage() {
  const { register: registerAccount } = useAuth()
  const navigate = useNavigate()
  const [formError, setFormError] = useState<string | null>(null)

  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useZodForm<RegisterValues>(registerSchema, {
    defaultValues: {
      first_name: '',
      last_name: '',
      country: DEFAULT_COUNTRY,
      phone: '',
      email: '',
      password: '',
      password_confirmation: '',
      accept_terms: false,
    },
  })

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null)
    try {
      const response = await registerAccount({
        first_name: values.first_name,
        last_name: values.last_name,
        phone_number: toInternational(values.country, values.phone),
        email: values.email || null,
        password: values.password,
        password_confirmation: values.password_confirmation,
        accept_terms: values.accept_terms,
      })
      const state: PhoneVerificationState = { dispatch: response.otp, justRegistered: true }
      navigate(paths.phoneVerification, { replace: true, state })
    } catch (error) {
      setFormError(applyApiErrors(error, setError, { phone_number: 'phone' }, FIELDS))
    }
  })

  return (
    <AuthCard
      title="Créer un compte"
      subtitle="Gratuit. Votre numéro de téléphone sera vérifié par un code."
      footer={
        <>
          Déjà inscrit ?{' '}
          <Link to={paths.login} className="font-semibold text-primary-700 underline">
            Se connecter
          </Link>
        </>
      }
    >
      <form onSubmit={onSubmit} noValidate className="space-y-5">
        {formError && <FormAlert tone="error">{formError}</FormAlert>}

        <div className="grid gap-5 sm:grid-cols-2">
          <Field label="Prénom" error={errors.first_name?.message}>
            {({ inputId, describedBy, invalid }) => (
              <TextInput
                {...register('first_name')}
                id={inputId}
                autoComplete="given-name"
                aria-describedby={describedBy}
                aria-invalid={invalid}
              />
            )}
          </Field>
          <Field label="Nom" error={errors.last_name?.message}>
            {({ inputId, describedBy, invalid }) => (
              <TextInput
                {...register('last_name')}
                id={inputId}
                autoComplete="family-name"
                aria-describedby={describedBy}
                aria-invalid={invalid}
              />
            )}
          </Field>
        </div>

        <PhoneField countryField={register('country')} phoneField={register('phone')} error={errors.phone} />

        <Field label="Adresse e-mail" optional error={errors.email?.message}>
          {({ inputId, describedBy, invalid }) => (
            <TextInput
              {...register('email')}
              id={inputId}
              type="email"
              autoComplete="email"
              aria-describedby={describedBy}
              aria-invalid={invalid}
            />
          )}
        </Field>

        <Field label="Mot de passe" error={errors.password?.message} hint={PASSWORD_HINT}>
          {({ inputId, describedBy, invalid }) => (
            <PasswordInput
              {...register('password')}
              id={inputId}
              autoComplete="new-password"
              aria-describedby={describedBy}
              aria-invalid={invalid}
            />
          )}
        </Field>

        <Field label="Confirmation du mot de passe" error={errors.password_confirmation?.message}>
          {({ inputId, describedBy, invalid }) => (
            <PasswordInput
              {...register('password_confirmation')}
              id={inputId}
              autoComplete="new-password"
              aria-describedby={describedBy}
              aria-invalid={invalid}
            />
          )}
        </Field>

        <div className="space-y-1.5">
          <label className="flex items-start gap-3 text-sm">
            <input
              type="checkbox"
              {...register('accept_terms')}
              aria-invalid={Boolean(errors.accept_terms)}
              className="mt-0.5 size-5 shrink-0 accent-primary-700"
            />
            <span>
              J'accepte les{' '}
              <Link to={paths.terms} target="_blank" className="font-medium text-primary-700 underline">
                conditions d'utilisation
              </Link>{' '}
              et la{' '}
              <Link to={paths.privacy} target="_blank" className="font-medium text-primary-700 underline">
                politique de confidentialité
              </Link>
              .
            </span>
          </label>
          {errors.accept_terms && <p className="text-sm text-danger">{errors.accept_terms.message}</p>}
        </div>

        <Button type="submit" size="lg" className="w-full" disabled={isSubmitting}>
          {isSubmitting ? 'Création du compte…' : 'Créer mon compte'}
        </Button>
      </form>
    </AuthCard>
  )
}
