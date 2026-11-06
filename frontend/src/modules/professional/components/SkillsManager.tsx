import { useQuery } from '@tanstack/react-query'
import { Plus, Search, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { Badge } from '../../../components/ui/Badge'
import { Button } from '../../../components/ui/Button'
import { FormAlert, SelectInput, TextInput } from '../../../components/ui/Form'
import { useDebouncedValue } from '../../../hooks/useDebouncedValue'
import { ApiError } from '../../../services/api'
import type { Id, ProfessionalSkill, SkillLevel } from '../../../types/profile'
import { referentialsApi } from '../../referentials/api'
import { professionalApi } from '../api'
import { SKILL_LEVELS } from '../labels'
import { useCollection } from '../useCollection'

function errorMessage(error: unknown) {
  return error instanceof ApiError ? error.message : 'Une erreur est survenue.'
}

/**
 * Recherche d'une compétence existante (autocomplétion tolérante aux fautes) avant
 * d'en proposer une nouvelle : cela évite les doublons dans le référentiel.
 */
export function SkillsManager({ professionId }: { professionId?: Id | null }) {
  const { query, create, update, remove } = useCollection<ProfessionalSkill>('skills', professionalApi.skills)
  const [search, setSearch] = useState('')
  const [level, setLevel] = useState<SkillLevel>('INTERMEDIATE')
  const [feedback, setFeedback] = useState<{ tone: 'success' | 'error'; text: string } | null>(null)
  const term = useDebouncedValue(search.trim())

  const suggestions = useQuery({
    queryKey: ['ref', 'skills', term],
    queryFn: () => referentialsApi.skills(term),
    enabled: term.length >= 2,
  })
  const professionSkills = useQuery({
    queryKey: ['ref', 'skills', 'profession', professionId],
    queryFn: () => referentialsApi.skills('', professionId as Id),
    enabled: Boolean(professionId),
  })

  const mine = query.data ?? []
  const owned = new Set(mine.map((item) => item.skill.id))
  const exactMatch = (suggestions.data ?? []).some((s) => s.name.toLowerCase() === term.toLowerCase())

  const add = (payload: { skill_id?: Id; skill_name?: string }, label: string) => {
    setFeedback(null)
    create.mutate(
      { ...payload, level },
      {
        onSuccess: () => {
          setFeedback({ tone: 'success', text: `« ${label} » ajoutée à votre profil.` })
          setSearch('')
        },
        onError: (error) => setFeedback({ tone: 'error', text: errorMessage(error) }),
      },
    )
  }

  const recommended = (professionSkills.data ?? []).filter((skill) => !owned.has(skill.id))

  return (
    <div className="space-y-5">
      <div className="space-y-3 rounded-2xl bg-sand-50 p-4">
        <div className="grid gap-3 sm:grid-cols-[1fr_12rem]">
          <label className="flex items-center gap-2 rounded-xl border border-line bg-white px-3">
            <Search aria-hidden="true" className="size-5 text-muted" />
            <span className="sr-only">Rechercher une compétence</span>
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Rechercher une compétence (ex. soudure)"
              className="min-h-11 w-full bg-transparent outline-none"
              maxLength={100}
            />
          </label>
          <SelectInput value={level} onChange={(event) => setLevel(event.target.value as SkillLevel)} aria-label="Niveau déclaré">
            {SKILL_LEVELS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </SelectInput>
        </div>

        {term.length >= 2 && (
          <ul className="space-y-1" aria-label="Compétences trouvées">
            {suggestions.isPending && <li className="text-sm text-muted">Recherche…</li>}
            {suggestions.data?.map((skill) => (
              <li key={skill.id} className="flex items-center justify-between gap-2 rounded-xl bg-white px-3 py-2">
                <span>
                  {skill.name}
                  {skill.status === 'PENDING' && <span className="ml-2 text-xs text-muted">(proposée par vous)</span>}
                </span>
                {owned.has(skill.id) ? (
                  <Badge tone="success">Déjà ajoutée</Badge>
                ) : (
                  <Button variant="ghost" className="min-h-9" disabled={create.isPending} onClick={() => add({ skill_id: skill.id }, skill.name)}>
                    <Plus aria-hidden="true" className="size-4" />
                    Ajouter
                  </Button>
                )}
              </li>
            ))}
            {suggestions.data && !exactMatch && (
              <li className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-dashed border-line px-3 py-2">
                <span className="text-sm text-muted">Vous ne trouvez pas votre compétence ?</span>
                <Button variant="secondary" className="min-h-9" disabled={create.isPending} onClick={() => add({ skill_name: term }, term)}>
                  Ajouter « {term} »
                </Button>
              </li>
            )}
          </ul>
        )}
        {recommended.length > 0 && term.length < 2 && (
          <div>
            <p className="mb-2 text-sm text-muted">Compétences courantes de votre métier :</p>
            <ul className="flex flex-wrap gap-2">
              {recommended.map((skill) => (
                <li key={skill.id}>
                  <button
                    type="button"
                    onClick={() => add({ skill_id: skill.id }, skill.name)}
                    disabled={create.isPending}
                    className="inline-flex min-h-9 items-center gap-1 rounded-full border border-primary-200 bg-white px-3 text-sm text-primary-800 hover:bg-primary-50"
                  >
                    <Plus aria-hidden="true" className="size-3.5" />
                    {skill.name}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}
        <p className="text-xs text-muted">
          Les niveaux sont déclaratifs : ils ne constituent pas une certification. Une nouvelle compétence est examinée par
          l’administration.
        </p>
      </div>

      {feedback && <FormAlert tone={feedback.tone}>{feedback.text}</FormAlert>}
      {query.isPending && <p className="text-sm text-muted">Chargement de vos compétences…</p>}
      {query.data && mine.length === 0 && <p className="text-sm text-muted">Aucune compétence pour le moment.</p>}

      <ul className="divide-y divide-line rounded-2xl border border-line bg-white empty:hidden" aria-label="Mes compétences">
        {mine.map((item) => (
          <li key={item.id} className="flex flex-col gap-3 p-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <p className="font-medium">{item.skill.name}</p>
              {item.skill.status === 'PENDING' && <p className="text-xs text-muted">Nouvelle compétence en cours d’examen</p>}
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <SelectInput
                value={item.level}
                aria-label={`Niveau pour ${item.skill.name}`}
                className="min-h-10 w-40"
                onChange={(event) => update.mutate({ id: item.id, payload: { level: event.target.value } })}
              >
                {SKILL_LEVELS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </SelectInput>
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={item.is_primary}
                  className="size-5 accent-primary-700"
                  onChange={(event) => update.mutate({ id: item.id, payload: { is_primary: event.target.checked } })}
                />
                Principale
              </label>
              <TextInput
                type="number"
                min={0}
                max={70}
                defaultValue={item.years_of_practice ?? ''}
                placeholder="Années"
                aria-label={`Années de pratique pour ${item.skill.name}`}
                className="min-h-10 w-24"
                onBlur={(event) => {
                  const value = event.target.value === '' ? null : Number(event.target.value)
                  if (value !== item.years_of_practice) update.mutate({ id: item.id, payload: { years_of_practice: value } })
                }}
              />
              <Button
                variant="ghost"
                className="min-h-10 px-2"
                aria-label={`Supprimer ${item.skill.name}`}
                disabled={remove.isPending}
                onClick={() => {
                  if (window.confirm(`Retirer « ${item.skill.name} » de votre profil ?`)) remove.mutate(item.id)
                }}
              >
                <Trash2 aria-hidden="true" className="size-4" />
              </Button>
            </div>
          </li>
        ))}
      </ul>
      {update.isError && <FormAlert tone="error">{errorMessage(update.error)}</FormAlert>}
    </div>
  )
}
