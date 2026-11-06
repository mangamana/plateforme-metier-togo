import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { Button } from '../../../components/ui/Button'
import { FormAlert } from '../../../components/ui/Form'
import { useZodForm } from '../../../hooks/useZodForm'
import { paths } from '../../../routes/paths'
import { authApi } from '../api'
import { AuthCard } from '../components/AuthCard'
import { PhoneField } from '../components/PhoneField'
import { applyApiErrors } from '../formErrors'
import { DEFAULT_COUNTRY, toInternational } from '../phone'
import { forgotPasswordSchema, type ForgotPasswordValues } from '../schemas'
import type { ResetPasswordState } from './ResetPasswordPage'

export function ForgotPasswordPage() {
  const navigate = useNavigate()
  const [formError, setFormError] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useZodForm<ForgotPasswordValues>(forgotPasswordSchema, { defaultValues: { country: DEFAULT_COUNTRY, phone: '' } })

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null)
    try {
      const dispatch = await authApi.requestPasswordReset(toInternational(values.country, values.phone))
      const state: ResetPasswordState = { country: values.country, phone: values.phone, dispatch }
      navigate(paths.resetPassword, { state })
    } catch (error) {
      setFormError(applyApiErrors(error, setError, { phone_number: 'phone' }))
    }
  })

  return (
    <AuthCard
      title="Mot de passe oublié"
      subtitle="Indiquez le numéro de votre compte : nous vous enverrons un code pour choisir un nouveau mot de passe."
      footer={
        <Link to={paths.login} className="font-semibold text-primary-700 underline">
          Retour à la connexion
        </Link>
      }
    >
      <form onSubmit={onSubmit} noValidate className="space-y-5">
        {formError && <FormAlert tone="error">{formError}</FormAlert>}
        <PhoneField countryField={register('country')} phoneField={register('phone')} error={errors.phone} />
        <Button type="submit" size="lg" className="w-full" disabled={isSubmitting}>
          {isSubmitting ? 'Envoi…' : 'Recevoir un code'}
        </Button>
      </form>
    </AuthCard>
  )
}
