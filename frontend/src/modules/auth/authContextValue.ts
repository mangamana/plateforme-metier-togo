import { createContext } from 'react'
import type { CurrentUser, RegisterResponse, SessionResponse } from '../../types/auth'
import type { RegisterPayload } from './api'

export type AuthStatus = 'loading' | 'authenticated' | 'anonymous'
export type SignOutReason = 'expired' | 'logged_out'

export type AuthContextValue = {
  status: AuthStatus
  user: CurrentUser | null
  /**
   * Motif de la dernière fin de session. ProtectedRoute le transmet à la page de connexion :
   * c'est le seul endroit qui redirige après une déconnexion ou une expiration.
   */
  signOutReason: SignOutReason | null
  login: (phoneNumber: string, password: string) => Promise<CurrentUser>
  register: (payload: RegisterPayload) => Promise<RegisterResponse>
  logout: () => Promise<void>
  /** Remplace l'utilisateur affiché (après une modification) ou le recharge depuis l'API. */
  setUser: (user: CurrentUser) => void
  reloadUser: () => Promise<void>
  /** Applique une nouvelle session (ex. après changement de mot de passe). */
  applySession: (session: SessionResponse) => void
}

export const AuthContext = createContext<AuthContextValue | null>(null)
/** Messages transmis à la page de connexion via l'état de navigation. */
export type LoginPageState = { from?: string; notice?: SignOutReason | 'password_reset' }
