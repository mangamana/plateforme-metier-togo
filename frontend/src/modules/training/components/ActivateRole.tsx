import { useMutation } from '@tanstack/react-query'
import { Button } from '../../../components/ui/Button'
import { FormAlert } from '../../../components/ui/Form'
import { errorMessage } from '../../../utils/errors'
import { authApi } from '../../auth/api'
import { useAuth } from '../../auth/useAuth'

/** Activation d'un rôle à activation libre (Apprenant, Formateur) ; l'API refuse tout autre rôle. */
export function ActivateRole({ role, label }: { role: 'LEARNER' | 'TRAINER'; label: string }) {
  const { reloadUser } = useAuth()
  const activate = useMutation({
    mutationFn: () => authApi.createRoleRequest(role),
    onSuccess: () => reloadUser(),
  })
  return (
    <div className="space-y-2">
      <Button onClick={() => activate.mutate()} disabled={activate.isPending}>
        {activate.isPending ? 'Activation…' : label}
      </Button>
      {activate.isError && <FormAlert tone="error">{errorMessage(activate.error)}</FormAlert>}
    </div>
  )
}
