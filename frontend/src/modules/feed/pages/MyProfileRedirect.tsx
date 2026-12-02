import { useQuery } from '@tanstack/react-query'
import { Navigate } from 'react-router'
import { LoadingState } from '../../../components/common/EmptyState'
import { paths } from '../../../routes/paths'
import { apiClient } from '../../../services/api'
import { useAuth } from '../../auth/useAuth'

/** Onglet « Profil » : l'artisan dont le profil est publié voit sa page publique, les autres leur espace. */
export function MyProfileRedirect() {
  const { user } = useAuth()
  const isProfessional = Boolean(user?.roles.some((role) => role.code === 'PROFESSIONAL'))
  const profile = useQuery({
    queryKey: ['my-profile-link'],
    queryFn: () => apiClient.get<{ slug: string; visibility_status: string }>('/profiles/me/').then((r) => r.data),
    enabled: isProfessional,
  })

  if (isProfessional && profile.isPending) return <LoadingState />
  if (profile.data?.visibility_status === 'PUBLISHED') {
    return <Navigate to={paths.publicProfile.replace(':slug', profile.data.slug)} replace />
  }
  return <Navigate to={paths.dashboard} replace />
}
