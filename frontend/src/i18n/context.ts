import { createContext, useContext } from 'react'
import { ee } from './ee'
import { fr, type TranslationKey } from './fr'
import { gej } from './gej'
import { kbp } from './kbp'

export const LANGUAGES = [
  { code: 'fr', name: 'Français' },
  { code: 'ee', name: 'Éwé' },
  { code: 'gej', name: 'Mina (gen)' },
  { code: 'kbp', name: 'Kabyè' },
] as const
export type LanguageCode = (typeof LANGUAGES)[number]['code']

const DICTIONARIES: Record<LanguageCode, Partial<Record<TranslationKey, string>>> = { fr, ee, gej, kbp }
export const STORAGE_KEY = 'artimets.language'

export const isLanguage = (value: unknown): value is LanguageCode => LANGUAGES.some((language) => language.code === value)

/** Traduit une clé ; repli sur le français, puis sur la clé elle-même (jamais de texte inventé). */
export function translate(language: LanguageCode, key: TranslationKey): string {
  return DICTIONARIES[language][key] ?? fr[key] ?? key
}

/** Vrai si au moins une chaîne est traduite dans cette langue. */
export const hasTranslations = (language: LanguageCode) => language === 'fr' || Object.keys(DICTIONARIES[language]).length > 0

export type LanguageValue = {
  language: LanguageCode
  setLanguage: (code: LanguageCode) => Promise<void>
  t: (key: TranslationKey) => string
}
export const LanguageContext = createContext<LanguageValue | null>(null)

export function useT(): LanguageValue {
  const context = useContext(LanguageContext)
  if (!context) return { language: 'fr', setLanguage: async () => undefined, t: (key) => translate('fr', key) }
  return context
}
