import { useQuery } from '@tanstack/react-query'
import { publicSettingsApi } from '../../modules/admin/api'

/** Bandeau d'information et de maintenance défini dans les paramètres (aucune donnée sensible). */
export function PlatformBanner() {
  const settings = useQuery({
    queryKey: ['public-settings'],
    queryFn: publicSettingsApi.get,
    staleTime: 60_000,
    retry: false,
  })
  const data = settings.data
  if (!data) return null
  const text = data.maintenance_mode
    ? data.maintenance_message || 'La plateforme est en maintenance : les modifications sont temporairement suspendues.'
    : data.public_message
  if (!text) return null
  return (
    <p
      role="status"
      className={`px-4 py-2 text-center text-sm ${data.maintenance_mode ? 'bg-sand-100 text-ink' : 'bg-primary-50 text-primary-900'}`}
    >
      {text}
    </p>
  )
}
