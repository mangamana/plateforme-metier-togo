import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { authApi } from '../modules/auth/api'
import { useAuth } from '../modules/auth/useAuth'
import { isLanguage, LanguageContext, STORAGE_KEY, translate, type LanguageCode, type LanguageValue } from './context'

function stored(): LanguageCode {
  try {
    const value = localStorage.getItem(STORAGE_KEY)
    if (isLanguage(value)) return value
  } catch {
    /* stockage indisponible : français */
  }
  return 'fr'
}

/** Langue de l'interface : choix explicite > préférence du compte > dernier choix local > français. */
export function LanguageProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth()
  const [chosen, setChosen] = useState<LanguageCode | null>(null)
  const [local] = useState<LanguageCode>(stored)
  const preferred = user?.preferred_language
  const language: LanguageCode = chosen ?? (isLanguage(preferred) ? preferred : local)

  useEffect(() => {
    document.documentElement.lang = language
  }, [language])

  const setLanguage = useCallback(
    async (code: LanguageCode) => {
      setChosen(code)
      try {
        localStorage.setItem(STORAGE_KEY, code)
      } catch {
        /* préférence non mémorisée localement */
      }
      if (user) await authApi.updateMe({ preferred_language: code })
    },
    [user],
  )

  const value = useMemo<LanguageValue>(
    () => ({ language, setLanguage, t: (key) => translate(language, key) }),
    [language, setLanguage],
  )
  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>
}
