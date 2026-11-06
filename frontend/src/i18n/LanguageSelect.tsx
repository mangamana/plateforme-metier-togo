import { useState } from 'react'
import { Field, FormAlert, SelectInput } from '../components/ui/Form'
import { errorMessage } from '../utils/errors'
import { hasTranslations, LANGUAGES, useT, type LanguageCode } from './context'

/** Choix de la langue de l'interface ; une langue sans traduction affiche le français, et le dit. */
export function LanguageSelect() {
  const { language, setLanguage, t } = useT()
  const [error, setError] = useState('')
  return (
    <div className="space-y-2">
      <Field label={t('language.label')} hint={t('language.hint')}>
        {({ inputId }) => (
          <SelectInput
            id={inputId}
            value={language}
            onChange={async (event) => {
              setError('')
              try {
                await setLanguage(event.target.value as LanguageCode)
              } catch (failure) {
                setError(errorMessage(failure))
              }
            }}
          >
            {LANGUAGES.map((item) => (
              <option key={item.code} value={item.code}>
                {item.name}
                {hasTranslations(item.code) ? '' : ' (bientôt)'}
              </option>
            ))}
          </SelectInput>
        )}
      </Field>
      {!hasTranslations(language) && <FormAlert tone="info">{t('common.fallbackNotice')}</FormAlert>}
      {error && <FormAlert tone="error">{error}</FormAlert>}
    </div>
  )
}
