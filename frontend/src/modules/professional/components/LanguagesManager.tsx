import { Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { Button } from '../../../components/ui/Button'
import { FormAlert, SelectInput } from '../../../components/ui/Form'
import { ApiError } from '../../../services/api'
import type { LanguageLevel, ProfileLanguage } from '../../../types/profile'
import { useLanguages } from '../../referentials/api'
import { professionalApi } from '../api'
import { LANGUAGE_LEVELS } from '../labels'
import { useCollection } from '../useCollection'

/** Langues parlées : la liste vient du référentiel administrable (/languages/). */
export function LanguagesManager() {
  const languages = useLanguages()
  const { query, create, update, remove } = useCollection<ProfileLanguage>('languages', professionalApi.languages)
  const [languageId, setLanguageId] = useState('')
  const [level, setLevel] = useState<LanguageLevel>('FLUENT')

  const owned = new Set((query.data ?? []).map((item) => item.language.id))
  const available = (languages.data ?? []).filter((language) => !owned.has(language.id))

  return (
    <div className="space-y-4">
      <form
        className="grid gap-3 rounded-2xl bg-sand-50 p-4 sm:grid-cols-[1fr_12rem_auto]"
        onSubmit={(event) => {
          event.preventDefault()
          if (!languageId) return
          create.mutate({ language_id: Number(languageId), level }, { onSuccess: () => setLanguageId('') })
        }}
      >
        <SelectInput value={languageId} onChange={(event) => setLanguageId(event.target.value)} aria-label="Langue">
          <option value="">Choisir une langue…</option>
          {available.map((language) => (
            <option key={language.id} value={language.id}>
              {language.name}
            </option>
          ))}
        </SelectInput>
        <SelectInput value={level} onChange={(event) => setLevel(event.target.value as LanguageLevel)} aria-label="Niveau">
          {LANGUAGE_LEVELS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </SelectInput>
        <Button type="submit" disabled={!languageId || create.isPending}>
          <Plus aria-hidden="true" className="size-4" />
          Ajouter
        </Button>
      </form>
      {create.isError && (
        <FormAlert tone="error">{create.error instanceof ApiError ? create.error.message : 'Ajout impossible.'}</FormAlert>
      )}
      {query.data?.length === 0 && <p className="text-sm text-muted">Aucune langue renseignée.</p>}
      <ul className="divide-y divide-line rounded-2xl border border-line bg-white empty:hidden" aria-label="Mes langues">
        {query.data?.map((item) => (
          <li key={item.id} className="flex flex-wrap items-center justify-between gap-2 p-3">
            <span className="font-medium">{item.language.name}</span>
            <div className="flex items-center gap-2">
              <SelectInput
                value={item.level}
                className="min-h-10 w-44"
                aria-label={`Niveau en ${item.language.name}`}
                onChange={(event) => update.mutate({ id: item.id, payload: { level: event.target.value } })}
              >
                {LANGUAGE_LEVELS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </SelectInput>
              <Button
                variant="ghost"
                className="min-h-10 px-2"
                aria-label={`Retirer ${item.language.name}`}
                onClick={() => {
                  if (window.confirm(`Retirer ${item.language.name} ?`)) remove.mutate(item.id)
                }}
              >
                <Trash2 aria-hidden="true" className="size-4" />
              </Button>
            </div>
          </li>
        ))}
      </ul>
    </div>
  )
}
