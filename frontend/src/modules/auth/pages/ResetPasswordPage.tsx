import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { Button } from '../../../components/ui/Button'
import { Field, FormAlert, PasswordInput, TextInput } from '../../../components/ui/Form'
import { useZodForm } from '../../../hooks/useZodForm'
import { paths } from '../../../routes/paths'
import type { OtpDispatch } from '../../../types/auth'
import { authApi } from '../api'
import type { LoginPageState } from '../authContextValue'
import { AuthCard } from '../components/AuthCard'
import { PhoneField } from '../components/PhoneField'
import { SmsDeliveryNotice } from '../components/SmsDeliveryNotice'
import { applyApiErrors } from '../formErrors'
import { DEFAULT_COUNTRY, toInternational } from '../phone'
import { PASSWORD_HINT, resetPasswordSchema, type ResetPasswordValues } from '../schemas'

export type ResetPasswordState = { country?: string; phone?: string; dispatch?: OtpDispatch & { detail?: string } }

export function ResetPasswordPage() {
  const navigate = useNavigate()
  const state = (useLocation().state ?? {}) as ResetPasswordState
  const [formError, setFormError] = useState<string | null>(null)

  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useZodForm<ResetPasswordValues>(resetPasswordSchema, {
    defaultValues: {
      country: state.country ?? DEFAULT_COUNTRY,
      phone: state.phone ?? '',
      code: '',
      new_password: '',
      new_password_confirmation: '',
    },
  })

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null)
    try {
      await authApi.confirmPasswordReset({
        phone_number: toInternational(values.country, values.phone),
        code: values.code,
        new_password: values.new_password,
        new_password_confirmation: values.new_password_confirmation,
      })
      const loginState: LoginPageState = { notice: 'password_reset' }
      navigate(paths.login, { replace: true, state: loginState })
    } catch (error) {
      const message = applyApiErrors(error, setError, { phone_number: 'phone' }, [
        'code',
        'new_password',
        'new_password_confirmation',
      ])
      if (message) setFormError(message)
    }
  })

  return (
    <AuthCard
      title="Nouveau mot de passe"
      subtitle="Saisissez le code reçu par SMS puis choisissez un nouveau mot de passe."
      footer={
        <Link to={paths.forgotPassword} className="font-semibold text-primary-700 underline">
          Je n'ai pas reçu de code
        </Link>
      }
    >
      <form onSubmit={onSubmit} noValidate className="space-y-5">
        {state.dispatch?.detail && <FormAlert tone="info">{state.dispatch.detail}</FormAlert>}
        <SmsDeliveryNotice dispatch={state.dispatch} />
        {formError && <FormAlert tone="error">{formError}</FormAlert>}

        <PhoneField countryField={register('country')} phoneField={register('phone')} error={errors.phone} />

        <Field label="Code reçu par SMS" error={errors.code?.message}>
          {({ inputId, describedBy, invalid }) => (
            <TextInput
              {...register('code')}
              id={inputId}
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              className="font-mono tracking-[0.3em]"
              aria-describedby={describedBy}
              aria-invalid={invalid}
            />
          )}
        </Field>

        <Field label="Nouveau mot de passe" error={errors.new_password?.message} hint={PASSWORD_HINT}>
          {({ inputId, describedBy, invalid }) => (
            <PasswordInput
              {...register('new_password')}
              id={inputId}
              autoComplete="new-password"
              aria-describedby={describedBy}
              aria-invalid={invalid}
            />
          )}
        </Field>

        <Field label="Confirmation du mot de passe" error={errors.new_password_confirmation?.message}>
          {({ inputId, describedBy, invalid }) => (
            <PasswordInput
              {...register('new_password_confirmation')}
              id={inputId}
              autoComplete="new-password"
              aria-describedby={describedBy}
              aria-invalid={invalid}
            />
          )}
        </Field>

        <Button type="submit" size="lg" className="w-full" disabled={isSubmitting}>
          {isSubmitting ? 'Enregistrement…' : 'Changer mon mot de passe'}
        </Button>
      </form>
    </AuthCard>
  )
}
