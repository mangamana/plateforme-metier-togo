import { useMutation, useQueryClient } from '@tanstack/react-query'
import type { ProfessionalProfile } from '../../types/profile'
import { MY_PROFILE_KEY } from './api'

/** Applique une réponse « profil » du serveur dans le cache (évite un rechargement). */
export function useProfileMutation<TArgs>(mutationFn: (args: TArgs) => Promise<ProfessionalProfile>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn,
    onSuccess: (profile) => {
      queryClient.setQueryData(MY_PROFILE_KEY, profile)
      void queryClient.invalidateQueries({ queryKey: ['professional', 'preview'] })
    },
  })
}
