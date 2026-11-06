import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import {
  clearSession,
  hasSessionHint,
  onSessionExpired,
  refreshSession,
  setAccessToken,
  setSessionHint,
} from '../../services/session'
import type { CurrentUser, SessionResponse } from '../../types/auth'
import { authApi, type RegisterPayload } from './api'
import { AuthContext, type AuthContextValue, type AuthStatus, type SignOutReason } from './authContextValue'

export function AuthProvider({ children }: { children: ReactNode }) {
  // Sans indice de session, inutile d'interroger l'API : l'état est connu immédiatement.
  const [status, setStatus] = useState<AuthStatus>(() => (hasSessionHint() ? 'loading' : 'anonymous'))
  const [user, setUserState] = useState<CurrentUser | null>(null)
  const [signOutReason, setSignOutReason] = useState<SignOutReason | null>(null)
  const queryClient = useQueryClient()

  const applySession = useCallback((session: SessionResponse) => {
    setAccessToken(session.access)
    setSessionHint(true)
    setUserState(session.user)
    setSignOutReason(null)
    setStatus('authenticated')
  }, [])

  const resetToAnonymous = useCallback(
    (reason: SignOutReason | null = null) => {
      clearSession()
      setSignOutReason(reason)
      setUserState(null)
      setStatus('anonymous')
      queryClient.clear()
    },
    [queryClient],
  )

  // Restauration de la session au chargement (cookie httpOnly → nouvel access token).
  useEffect(() => {
    if (!hasSessionHint()) return
    let cancelled = false
    refreshSession()
      .then((session) => !cancelled && applySession(session))
      .catch(() => !cancelled && resetToAnonymous())
    return () => {
      cancelled = true
    }
  }, [applySession, resetToAnonymous])

  // Session expirée pendant l'utilisation : la page privée affichée redirige vers la connexion.
  useEffect(() => onSessionExpired(() => resetToAnonymous('expired')), [resetToAnonymous])

  const login = useCallback(
    async (phoneNumber: string, password: string) => {
      const session = await authApi.login(phoneNumber, password)
      applySession(session)
      return session.user
    },
    [applySession],
  )

  const register = useCallback(
    async (payload: RegisterPayload) => {
      const response = await authApi.register(payload)
      applySession(response)
      return response
    },
    [applySession],
  )

  const logout = useCallback(async () => {
    try {
      await authApi.logout()
    } finally {
      // Même si le serveur est injoignable, la session locale est effacée.
      resetToAnonymous('logged_out')
    }
  }, [resetToAnonymous])

  const reloadUser = useCallback(async () => {
    setUserState(await authApi.me())
  }, [])

  const value = useMemo<AuthContextValue>(
    () => ({ status, user, signOutReason, login, register, logout, setUser: setUserState, reloadUser, applySession }),
    [status, user, signOutReason, login, register, logout, reloadUser, applySession],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
