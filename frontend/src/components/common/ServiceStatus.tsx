import { CircleAlert, CircleCheck, CircleOff, LoaderCircle } from 'lucide-react'
import type { ServiceState } from '../../hooks/useSystemStatus'
import { Badge } from '../ui/Badge'

/** Indicateur d'état : toujours une icône et un texte, jamais la couleur seule. */
const presentation: Record<ServiceState, { label: string; tone: 'neutral' | 'success' | 'danger' | 'warning' }> = {
  loading: { label: 'Vérification…', tone: 'neutral' },
  operational: { label: 'Opérationnel', tone: 'success' },
  error: { label: 'En erreur', tone: 'danger' },
  unavailable: { label: 'Indisponible', tone: 'warning' },
}

const icons = {
  loading: <LoaderCircle aria-hidden="true" className="size-3.5 animate-spin" />,
  operational: <CircleCheck aria-hidden="true" className="size-3.5" />,
  error: <CircleAlert aria-hidden="true" className="size-3.5" />,
  unavailable: <CircleOff aria-hidden="true" className="size-3.5" />,
}

export function ServiceStatusBadge({ state }: { state: ServiceState }) {
  const { label, tone } = presentation[state]
  return (
    <Badge tone={tone} icon={icons[state]}>
      {label}
    </Badge>
  )
}
