import { CircleAlert, CircleCheck } from 'lucide-react'
import { useState } from 'react'
import { Badge } from '../../../components/ui/Badge'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { Field, FormAlert, PasswordInput, TextInput } from '../../../components/ui/Form'
import { LanguageSelect } from '../../../i18n/LanguageSelect'
import { useZodForm } from '../../../hooks/useZodForm'
import { paths } from '../../../routes/paths'
import { ApiError } from '../../../services/api'
import { authApi } from '../api'
import { applyApiErrors } from '../formErrors'
import { formatPhone } from '../phone'
import {
  PASSWORD_HINT,
  changePasswordSchema,
  profileSchema,
  type ChangePasswordValues,
  type ProfileValues,
} from '../schemas'
import { useAuth } from '../useAuth'

type Feedback = { tone: 'success' | 'error'; text: string } | null

function ProfileForm() {
  const { user, setUser } = useAuth()
  const [feedback, setFeedback] = useState<Feedback>(null)
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting, isDirty },
    reset,
  } = useZodForm<ProfileValues>(profileSchema, {
    defaultValues: {
      first_name: user?.first_name ?? '',
      last_name: user?.last_name ?? '',
      display_name: user?.display_name ?? '',
      email: user?.email ?? '',
    },
  })

  const onSubmit = handleSubmit(async (values) => {
    setFeedback(null)
    try {
      const updated = await authApi.updateMe({ ...values, email: values.email || null })
      setUser(updated)
      reset({ ...values, email: updated.email ?? '' })
      setFeedback({ tone: 'success', text: 'Vos informations ont été enregistrées.' })
    } catch (error) {
      const message = applyApiErrors(error, setError, {}, ['first_name', 'last_name', 'display_name', 'email'])
      if (message) setFeedback({ tone: 'error', text: message })
    }
  })

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-5" aria-labelledby="profile-title">
      <h2 id="profile-title" className="text-lg font-semibold">
        Informations personnelles
      </h2>
      {feedback && <FormAlert tone={feedback.tone}>{feedback.text}</FormAlert>}
      <div className="grid gap-5 sm:grid-cols-2">
        <Field label="Prénom" error={errors.first_name?.message}>
          {({ inputId, describedBy, invalid }) => (
            <TextInput {...register('first_name')} id={inputId} aria-describedby={describedBy} aria-invalid={invalid} />
          )}
        </Field>
        <Field label="Nom" error={errors.last_name?.message}>
          {({ inputId, describedBy, invalid }) => (
            <TextInput {...register('last_name')} id={inputId} aria-describedby={describedBy} aria-invalid={invalid} />
          )}
        </Field>
      </div>
      <Field
        label="Nom d'affichage"
        optional
        error={errors.display_name?.message}
        hint="Nom présenté publiquement plus tard (par exemple le nom de votre atelier)."
      >
        {({ inputId, describedBy, invalid }) => (
          <TextInput {...register('display_name')} id={inputId} aria-describedby={describedBy} aria-invalid={invalid} />
        )}
      </Field>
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
      <Button type="submit" disabled={isSubmitting || !isDirty}>
        {isSubmitting ? 'Enregistrement…' : 'Enregistrer'}
      </Button>
    </form>
  )
}

function ChangePasswordForm() {
  const { applySession } = useAuth()
  const [feedback, setFeedback] = useState<Feedback>(null)
  const {
    register,
    handleSubmit,
    setError,
    reset,
    formState: { errors, isSubmitting },
  } = useZodForm<ChangePasswordValues>(changePasswordSchema, {
    defaultValues: { current_password: '', new_password: '', new_password_confirmation: '' },
  })

  const onSubmit = handleSubmit(async (values) => {
    setFeedback(null)
    try {
      applySession(await authApi.changePassword(values))
      reset()
      setFeedback({
        tone: 'success',
        text: 'Mot de passe modifié. Vos autres appareils ont été déconnectés.',
      })
    } catch (error) {
      const message = applyApiErrors(error, setError, {}, [
        'current_password',
        'new_password',
        'new_password_confirmation',
      ])
      if (message) setFeedback({ tone: 'error', text: message })
    }
  })

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-5" aria-labelledby="password-title">
      <h2 id="password-title" className="text-lg font-semibold">
        Changer de mot de passe
      </h2>
      {feedback && <FormAlert tone={feedback.tone}>{feedback.text}</FormAlert>}
      <Field label="Mot de passe actuel" error={errors.current_password?.message}>
        {({ inputId, describedBy, invalid }) => (
          <PasswordInput
            {...register('current_password')}
            id={inputId}
            autoComplete="current-password"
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
      <Field label="Confirmation du nouveau mot de passe" error={errors.new_password_confirmation?.message}>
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
      <Button type="submit" disabled={isSubmitting}>
        {isSubmitting ? 'Modification…' : 'Modifier le mot de passe'}
      </Button>
    </form>
  )
}

function SessionsCard() {
  const { logout } = useAuth()
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)

  return (
    <Card className="space-y-3">
      <h2 className="text-lg font-semibold">Sessions</h2>
      <p className="text-sm text-muted">
        En cas de perte de téléphone ou de doute, déconnectez votre compte de tous les appareils, y compris celui-ci.
      </p>
      {error && <FormAlert tone="error">{error}</FormAlert>}
      <Button
        variant="secondary"
        disabled={pending}
        onClick={async () => {
          if (!window.confirm('Se déconnecter de tous les appareils ?')) return
          setPending(true)
          setError(null)
          try {
            await authApi.logoutAll()
            await logout()
          } catch (exc) {
            setError(exc instanceof ApiError ? exc.message : 'Opération impossible.')
            setPending(false)
          }
        }}
      >
        {pending ? 'Déconnexion…' : 'Se déconnecter de tous les appareils'}
      </Button>
    </Card>
  )
}

export function AccountPage() {
  const { user } = useAuth()
  if (!user) return null

  return (
    <Container className="max-w-3xl space-y-6 py-10">
      <div>
        <p className="text-sm font-medium text-accent-700">Mon compte</p>
        <h1 className="text-3xl font-bold text-primary-900">Gérer mon compte</h1>
      </div>

      <Card className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <p className="text-sm text-muted">Numéro de téléphone (identifiant de connexion)</p>
          <p className="font-medium">{formatPhone(user.phone_number)}</p>
        </div>
        {user.phone_verified ? (
          <Badge tone="success" icon={<CircleCheck aria-hidden="true" className="size-3.5" />}>
            Vérifié
          </Badge>
        ) : (
          <ButtonLink to={paths.phoneVerification} variant="secondary">
            <CircleAlert aria-hidden="true" className="size-4" />
            Vérifier mon numéro
          </ButtonLink>
        )}
      </Card>

      <Card>
        <ProfileForm />
      </Card>
      <Card>
        <ChangePasswordForm />
      </Card>
      <Card>
        <LanguageSelect />
      </Card>
      <SessionsCard />
    </Container>
  )
}
