import { useQuery } from '@tanstack/react-query'
import { CircleCheck } from 'lucide-react'
import { useState } from 'react'
import { useLocation } from 'react-router'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Field, FormAlert, TextInput } from '../../../components/ui/Form'
import { formatDuration, useCountdown } from '../../../hooks/useCountdown'
import { useZodForm } from '../../../hooks/useZodForm'
import { paths } from '../../../routes/paths'
import { ApiError } from '../../../services/api'
import type { OtpDispatch } from '../../../types/auth'
import { authApi } from '../api'
import { AuthCard } from '../components/AuthCard'
import { SmsDeliveryNotice } from '../components/SmsDeliveryNotice'
import { applyApiErrors } from '../formErrors'
import { otpSchema, type OtpValues } from '../schemas'
import { useAuth } from '../useAuth'

export type PhoneVerificationState = { dispatch?: OtpDispatch | null; justRegistered?: boolean }

export function PhoneVerificationPage() {
  const { user, setUser } = useAuth()
  const state = (useLocation().state ?? {}) as PhoneVerificationState
  const [dispatch, setDispatch] = useState<OtpDispatch | null>(state.dispatch ?? null)
  const [formError, setFormError] = useState<string | null>(
    state.justRegistered && !state.dispatch
      ? "Votre compte est créé, mais le code n'a pas pu être envoyé. Demandez un nouveau code."
      : null,
  )
  const [sending, setSending] = useState(false)
  const resend = useCountdown(state.dispatch?.resend_available_in ?? 0)
  const expiry = useCountdown(state.dispatch?.expires_in ?? 0)

  // État serveur : un code est-il actif, quand peut-on en redemander un ?
  const status = useQuery({
    queryKey: ['auth', 'phone-status'],
    queryFn: async () => {
      const data = await authApi.phoneStatus()
      if (!state.dispatch) resend.restart(data.resend_available_in)
      return data
    },
    enabled: Boolean(user && !user.phone_verified),
    staleTime: Infinity,
  })

  const {
    register,
    handleSubmit,
    setError,
    reset,
    formState: { errors, isSubmitting },
  } = useZodForm<OtpValues>(otpSchema, { defaultValues: { code: '' } })

  if (!user) return null

  if (user.phone_verified) {
    return (
      <AuthCard title="Numéro vérifié">
        <FormAlert tone="success">
          <span className="flex items-center gap-2">
            <CircleCheck aria-hidden="true" className="size-4" />
            Votre numéro de téléphone est vérifié.
          </span>
        </FormAlert>
        <ButtonLink to={paths.dashboard} size="lg" className="mt-6 w-full">
          Accéder à mon espace
        </ButtonLink>
      </AuthCard>
    )
  }

  const hasPreviousCode = Boolean(dispatch) || Boolean(status.data?.has_active_code)

  const sendCode = async () => {
    setFormError(null)
    setSending(true)
    try {
      const result = hasPreviousCode ? await authApi.resendOtp() : await authApi.sendOtp()
      setDispatch(result)
      resend.restart(result.resend_available_in)
      expiry.restart(result.expires_in)
      reset({ code: '' })
    } catch (error) {
      if (error instanceof ApiError && error.code === 'otp_rate_limited') {
        const wait = Number(error.message.match(/\d+/)?.[0] ?? 0)
        if (wait) resend.restart(wait)
      }
      setFormError(error instanceof ApiError ? error.message : 'Envoi impossible pour le moment.')
    } finally {
      setSending(false)
    }
  }

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null)
    try {
      setUser(await authApi.verifyOtp(values.code))
    } catch (error) {
      const message = applyApiErrors(error, setError, {}, ['code'])
      if (message) setError('code', { type: 'server', message })
    }
  })

  return (
    <AuthCard
      title="Vérifiez votre numéro"
      subtitle={
        <>
          Saisissez le code à 6 chiffres envoyé au{' '}
          <strong>{dispatch?.phone_number_masked ?? status.data?.phone_number_masked ?? 'numéro de votre compte'}</strong>.
        </>
      }
    >
      <div className="space-y-5">
        {state.justRegistered && <FormAlert tone="success">Votre compte a été créé.</FormAlert>}
        {formError && <FormAlert tone="error">{formError}</FormAlert>}
        <SmsDeliveryNotice dispatch={dispatch} />

        <form onSubmit={onSubmit} noValidate className="space-y-5">
          <Field
            label="Code de vérification"
            error={errors.code?.message}
            hint={expiry.seconds > 0 ? `Ce code expire dans ${formatDuration(expiry.seconds)}.` : undefined}
          >
            {({ inputId, describedBy, invalid }) => (
              <TextInput
                {...register('code')}
                id={inputId}
                inputMode="numeric"
                autoComplete="one-time-code"
                maxLength={6}
                placeholder="••••••"
                className="text-center font-mono text-2xl tracking-[0.5em]"
                aria-describedby={describedBy}
                aria-invalid={invalid}
              />
            )}
          </Field>
          <Button type="submit" size="lg" className="w-full" disabled={isSubmitting}>
            {isSubmitting ? 'Vérification…' : 'Valider le code'}
          </Button>
        </form>

        <div className="border-t border-line pt-5 text-center text-sm">
          {resend.seconds > 0 ? (
            <p className="text-muted" aria-live="polite">
              Vous pourrez demander un nouveau code dans {formatDuration(resend.seconds)}.
            </p>
          ) : (
            <Button variant="ghost" onClick={sendCode} disabled={sending || status.isPending}>
              {sending ? 'Envoi…' : hasPreviousCode ? 'Renvoyer le code' : 'Recevoir un code'}
            </Button>
          )}
        </div>

        <p className="text-center text-sm">
          <ButtonLink to={paths.dashboard} variant="ghost">
            Plus tard
          </ButtonLink>
        </p>
      </div>
    </AuthCard>
  )
}
