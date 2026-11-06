import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Hammer } from 'lucide-react'
import type { ReactNode } from 'react'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Container } from '../../../components/ui/Container'
import { FormAlert } from '../../../components/ui/Form'
import { paths } from '../../../routes/paths'
import { ApiError } from '../../../services/api'
import type { ProfessionalProfile } from '../../../types/profile'
import { useAuth } from '../../auth/useAuth'
import { MY_PROFILE_KEY, professionalApi, useMyProfile } from '../api'

function Notice({ title, children }: { title: string; children: ReactNode }) {
  return (
    <Container className="max-w-xl py-16 text-center">
      <span className="mx-auto mb-5 inline-flex size-14 items-center justify-center rounded-2xl bg-primary-50 text-primary-700">
        <Hammer aria-hidden="true" className="size-7" />
      </span>
      <h1 className="text-2xl font-bold text-primary-900">{title}</h1>
      <div className="mt-3 space-y-5 text-muted">{children}</div>
    </Container>
  )
}

/**
 * Conditions d'accès à l'espace professionnel (confort d'utilisation ; l'API contrôle aussi) :
 * rôle PROFESSIONAL actif, puis existence du profil (création proposée sinon).
 */
export function ProfessionalGate({ children }: { children: (profile: ProfessionalProfile) => ReactNode }) {
  const { user } = useAuth()
  const hasRole = Boolean(user?.roles.some((role) => role.code === 'PROFESSIONAL'))
  // Sans le rôle, aucun appel : l'API répondrait 403 (et journaliserait un accès refusé).
  const profile = useMyProfile(hasRole)
  const queryClient = useQueryClient()
  const create = useMutation({
    mutationFn: professionalApi.create,
    onSuccess: (created) => queryClient.setQueryData(MY_PROFILE_KEY, created),
  })

  if (!hasRole) {
    return (
      <Notice title="Espace professionnel">
        <p>Activez d’abord le rôle « Professionnel / artisan » depuis votre espace personnel. L’activation est immédiate.</p>
        <ButtonLink to={paths.dashboard}>Aller à mon espace</ButtonLink>
      </Notice>
    )
  }
  if (profile.isPending) {
    return (
      <p role="status" className="py-24 text-center text-muted">
        Chargement de votre profil…
      </p>
    )
  }
  if (profile.isError) {
    return (
      <Container className="max-w-xl py-16">
        <FormAlert tone="error">Impossible de charger votre profil. Vérifiez votre connexion puis réessayez.</FormAlert>
      </Container>
    )
  }
  if (profile.data === null) {
    return (
      <Notice title="Créez votre profil professionnel">
        <p>
          Présentez votre métier, vos compétences et vos réalisations. Vous pourrez le compléter progressivement : il reste
          en brouillon tant que vous ne le publiez pas.
        </p>
        {create.isError && (
          <FormAlert tone="error">{create.error instanceof ApiError ? create.error.message : 'Création impossible.'}</FormAlert>
        )}
        <Button size="lg" disabled={create.isPending} onClick={() => create.mutate()}>
          {create.isPending ? 'Création…' : 'Créer mon profil professionnel'}
        </Button>
      </Notice>
    )
  }
  return <>{children(profile.data)}</>
}
