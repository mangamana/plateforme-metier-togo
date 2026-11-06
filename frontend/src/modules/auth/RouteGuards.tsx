/**
 * Gardes de routes. Elles améliorent l'expérience (redirections, messages) mais ne
 * protègent rien à elles seules : chaque endpoint est contrôlé par le backend.
 */
import { LoaderCircle, ShieldAlert } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { Navigate, Outlet, useLocation } from 'react-router'
import { ButtonLink } from '../../components/ui/Button'
import { Container } from '../../components/ui/Container'
import { paths } from '../../routes/paths'
import type { CurrentUser } from '../../types/auth'
import type { LoginPageState } from './authContextValue'
import { useAuth } from './useAuth'

export function SessionLoading() {
  return (
    <div role="status" className="flex items-center justify-center gap-2 py-24 text-muted">
      <LoaderCircle aria-hidden="true" className="size-5 animate-spin" />
      Chargement de votre session…
    </div>
  )
}

/**
 * Pages privées : redirige vers la connexion en mémorisant la page demandée.
 * C'est aussi l'unique point de redirection après une déconnexion ou une expiration de session.
 */
export function ProtectedRoute({ children }: { children?: ReactNode }) {
  const { status, signOutReason } = useAuth()
  const location = useLocation()

  if (status === 'loading') return <SessionLoading />
  if (status === 'anonymous') {
    const state: LoginPageState =
      signOutReason === 'logged_out'
        ? { notice: 'logged_out' }
        : { from: location.pathname + location.search, notice: signOutReason ?? undefined }
    return <Navigate to={paths.login} replace state={state} />
  }
  return children ?? <Outlet />
}

/**
 * Pages réservées aux visiteurs (connexion, inscription…). Seul un utilisateur DÉJÀ connecté
 * en arrivant est renvoyé vers son espace : après une connexion ou une inscription faite sur
 * la page, c'est la page elle-même qui choisit la destination (page demandée, vérification…).
 */
export function GuestRoute({ children }: { children?: ReactNode }) {
  const { status } = useAuth()
  // État à l'arrivée sur la page, figé au premier rendu.
  const [arrivedAnonymous] = useState(status === 'anonymous')

  if (status === 'loading') return <SessionLoading />
  if (status === 'authenticated' && !arrivedAnonymous) return <Navigate to={paths.dashboard} replace />
  return children ?? <Outlet />
}

export function AccessDenied({ message }: { message?: string }) {
  return (
    <Container className="flex max-w-xl flex-col items-center py-20 text-center">
      <span className="mb-5 inline-flex size-14 items-center justify-center rounded-2xl bg-red-50 text-danger">
        <ShieldAlert aria-hidden="true" className="size-7" />
      </span>
      <p className="text-sm font-semibold text-danger">Erreur 403</p>
      <h1 className="mt-1 text-2xl font-bold text-primary-900">Accès refusé</h1>
      <p className="mt-3 text-muted">{message ?? "Votre compte ne dispose pas des droits nécessaires pour cette page."}</p>
      <ButtonLink to={paths.dashboard} className="mt-8" variant="secondary">
        Retour à mon espace
      </ButtonLink>
    </Container>
  )
}

/** Restreint une page à certains utilisateurs (à placer sous ProtectedRoute). */
export function RequireAccess({ allow, children }: { allow: (user: CurrentUser) => boolean; children?: ReactNode }) {
  const { user } = useAuth()
  if (!user || !allow(user)) return <AccessDenied />
  return children ?? <Outlet />
}
