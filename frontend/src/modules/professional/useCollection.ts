import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import type { Id } from '../../types/profile'
import { MY_PROFILE_KEY } from './api'

type CollectionApi<T> = {
  list: () => Promise<T[]>
  create: (payload: object) => Promise<T>
  update: (id: Id, payload: object) => Promise<T>
  remove: (id: Id) => Promise<void>
}

/**
 * Liste d'éléments de mon profil + mutations. Chaque modification rafraîchit aussi
 * le profil (pourcentage de complétion recalculé par le serveur).
 */
export function useCollection<T>(name: string, api: CollectionApi<T>) {
  const queryClient = useQueryClient()
  const key = ['professional', name]
  const refresh = () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: key }),
      queryClient.invalidateQueries({ queryKey: MY_PROFILE_KEY }),
    ])

  return {
    query: useQuery({ queryKey: key, queryFn: api.list }),
    create: useMutation({ mutationFn: api.create, onSuccess: refresh }),
    update: useMutation({ mutationFn: ({ id, payload }: { id: Id; payload: object }) => api.update(id, payload), onSuccess: refresh }),
    remove: useMutation({ mutationFn: api.remove, onSuccess: refresh }),
  }
}
