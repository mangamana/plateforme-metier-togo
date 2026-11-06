import { Link, useLocation, useNavigate } from 'react-router'
import { useState } from 'react'
import { Button } from '../../../components/ui/Button'
import { Field, FormAlert, PasswordInput } from '../../../components/ui/Form'
import { useZodForm } from '../../../hooks/useZodForm'
import { paths } from '../../../routes/paths'
import type { LoginPageState } from '../authContextValue'
import { AuthCard } from '../components/AuthCard'
import { PhoneField } from '../components/PhoneField'
import { applyApiErrors } from '../formErrors'
import { DEFAULT_COUNTRY, toInternational } from '../phone'
import { loginSchema, type LoginValues } from '../schemas'
import { useAuth } from '../useAuth'

const NOTICES: Record<NonNullable<LoginPageState['notice']>, { tone: 'info' | 'success'; text: string }> = {
  expired: { tone: 'info', text: 'Votre session a expiré. Veuillez vous reconnecter.' },
  logged_out: { tone: 'success', text: 'Vous avez été déconnecté.' },
  password_reset: { tone: 'success', text: 'Votre mot de passe a été réinitialisé. Vous pouvez vous connecter.' },
}

/** N'accepte qu'un chemin interne comme destination après connexion (pas de redirection ouverte). */
function safeRedirect(from: string | undefined): string {
  return from && from.startsWith('/') && !from.startsWith('//') ? from : paths.dashboard
}

export function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const state = (useLocation().state ?? {}) as LoginPageState
  const [formError, setFormError] = useState<string | null>(null)

  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useZodForm<LoginValues>(loginSchema, { defaultValues: { country: DEFAULT_COUNTRY, phone: '', password: '' } })

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null)
    try {
      await login(toInternational(values.country, values.phone), values.password)
      navigate(safeRedirect(state.from), { replace: true })
    } catch (error) {
      setFormError(applyApiErrors(error, setError, { phone_number: 'phone' }, ['password']))
    }
  })

  const notice = state.notice ? NOTICES[state.notice] : null

  return (
    <AuthCard
      title="Connexion"
      subtitle="Accédez à votre espace avec votre numéro de téléphone."
      footer={
        <>
          Pas encore de compte ?{' '}
          <Link to={paths.register} className="font-semibold text-primary-700 underline">
            Créer un compte
          </Link>
        </>
      }
    >
      <form onSubmit={onSubmit} noValidate className="space-y-5">
        {notice && <FormAlert tone={notice.tone}>{notice.text}</FormAlert>}
        {formError && <FormAlert tone="error">{formError}</FormAlert>}

        <PhoneField countryField={register('country')} phoneField={register('phone')} error={errors.phone} />

        <Field label="Mot de passe" error={errors.password?.message}>
          {({ inputId, describedBy, invalid }) => (
            <PasswordInput
              {...register('password')}
              id={inputId}
              autoComplete="current-password"
              aria-describedby={describedBy}
              aria-invalid={invalid}
            />
          )}
        </Field>

        <div className="flex justify-end">
          <Link to={paths.forgotPassword} className="text-sm font-medium text-primary-700 underline">
            Mot de passe oublié ?
          </Link>
        </div>

        <Button type="submit" size="lg" className="w-full" disabled={isSubmitting}>
          {isSubmitting ? 'Connexion…' : 'Se connecter'}
        </Button>
      </form>
    </AuthCard>
  )
}
