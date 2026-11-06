import { Search } from 'lucide-react'
import type { ReactNode } from 'react'
import { ButtonLink } from '../../../components/ui/Button'
import { Container } from '../../../components/ui/Container'
import { paths } from '../../../routes/paths'
import type { RoleCode } from '../../../types/auth'
import { useAuth } from '../../auth/useAuth'

const TITLES: Partial<Record<RoleCode, string>> = {
  CLIENT: 'Espace client',
  PROFESSIONAL: 'Espace professionnel',
}

/**
 * Confort d'utilisation : explique comment obtenir le rôle requis (l'API contrôle de toute façon
 * chaque appel et répond 403 sans le rôle).
 */
export function RoleGate({ role, children }: { role: RoleCode; children: ReactNode }) {
  const { user } = useAuth()
  if (user?.roles.some((item) => item.code === role)) return <>{children}</>
  return (
    <Container className="max-w-xl py-16 text-center">
      <span className="mx-auto mb-5 inline-flex size-14 items-center justify-center rounded-2xl bg-primary-50 text-primary-700">
        <Search aria-hidden="true" className="size-7" />
      </span>
      <h1 className="text-2xl font-bold text-primary-900">{TITLES[role] ?? 'Accès réservé'}</h1>
      <p className="mt-3 text-muted">
        Cette page nécessite le rôle « {role === 'CLIENT' ? 'Client' : 'Professionnel / artisan'} ». Vous pouvez
        l’activer depuis votre espace personnel.
      </p>
      <div className="mt-5 flex justify-center">
        <ButtonLink to={paths.dashboard}>Aller à mon espace</ButtonLink>
      </div>
    </Container>
  )
}

export const ClientGate = ({ children }: { children: ReactNode }) => <RoleGate role="CLIENT">{children}</RoleGate>
export const ProGate = ({ children }: { children: ReactNode }) => <RoleGate role="PROFESSIONAL">{children}</RoleGate>
