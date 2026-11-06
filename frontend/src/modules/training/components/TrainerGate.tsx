import { Presentation } from 'lucide-react'
import type { ReactNode } from 'react'
import { Container } from '../../../components/ui/Container'
import { useAuth } from '../../auth/useAuth'
import { ActivateRole } from './ActivateRole'

/** Confort d'utilisation : l'API contrôle de toute façon le rôle (403 sinon). */
export function TrainerGate({ children }: { children: ReactNode }) {
  const { user } = useAuth()
  if (user?.roles.some((role) => role.code === 'TRAINER' || role.code === 'TRAINING_CENTER')) return <>{children}</>
  return (
    <Container className="max-w-xl space-y-4 py-16 text-center">
      <Presentation aria-hidden="true" className="mx-auto size-12 text-primary-700" />
      <h1 className="text-2xl font-bold text-primary-900">Espace formateur</h1>
      <p className="text-muted">Activez le rôle « Formateur indépendant » pour publier des formations et accompagner des apprenants.</p>
      <div className="flex justify-center">
        <ActivateRole role="TRAINER" label="Activer le rôle Formateur" />
      </div>
    </Container>
  )
}
