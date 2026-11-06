import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Presentation } from 'lucide-react'
import { useState } from 'react'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Checkbox, Field, FormAlert, SelectInput, TextArea, TextInput } from '../../../components/ui/Form'
import { Container } from '../../../components/ui/Container'
import { paths } from '../../../routes/paths'
import { ApiError, apiClient } from '../../../services/api'
import type { Id, TrainerProfile, TrainingFormat } from '../../../types/profile'
import { optionalNumber } from '../../../utils/format'
import { useAuth } from '../../auth/useAuth'
import { useCategories, useLanguages, useProfessions } from '../../referentials/api'
import { TRAINING_FORMATS } from '../labels'

const KEY = ['trainer', 'me']

const trainerApi = {
  me: async (): Promise<TrainerProfile | null> => {
    try {
      return (await apiClient.get<TrainerProfile>('/trainer-profiles/me/')).data
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) return null
      throw error
    }
  },
  save: (exists: boolean, payload: object) =>
    (exists ? apiClient.patch<TrainerProfile>('/trainer-profiles/me/', payload) : apiClient.post<TrainerProfile>('/trainer-profiles/me/', payload)).then(
      (r) => r.data,
    ),
}

function DomainPicker({
  selected,
  onChange,
  initialNames,
}: {
  selected: Id[]
  onChange: (ids: Id[]) => void
  initialNames: Record<Id, string>
}) {
  const categories = useCategories()
  const [category, setCategory] = useState<Id | null>(null)
  const professions = useProfessions(category)
  const [names, setNames] = useState<Record<Id, string>>(initialNames)

  return (
    <div className="space-y-2">
      <div className="grid gap-2 sm:grid-cols-2">
        <SelectInput aria-label="Catégorie du domaine" value={category ?? ''} onChange={(e) => setCategory(e.target.value ? Number(e.target.value) : null)}>
          <option value="">Catégorie…</option>
          {categories.data?.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </SelectInput>
        <SelectInput
          aria-label="Ajouter un domaine"
          value=""
          disabled={!category}
          onChange={(e) => {
            const id = Number(e.target.value)
            const profession = professions.data?.find((p) => p.id === id)
            if (profession && !selected.includes(id)) {
              setNames((current) => ({ ...current, [id]: profession.name }))
              onChange([...selected, id])
            }
          }}
        >
          <option value="">Ajouter un métier enseigné…</option>
          {professions.data?.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </SelectInput>
      </div>
      <ul className="flex flex-wrap gap-2" aria-label="Domaines de formation">
        {selected.map((id) => (
          <li key={id}>
            <button
              type="button"
              className="rounded-full border border-primary-200 bg-primary-50 px-3 py-1 text-sm text-primary-800"
              onClick={() => onChange(selected.filter((value) => value !== id))}
              aria-label={`Retirer ${names[id] ?? `le domaine ${id}`}`}
            >
              {names[id] ?? `Domaine n° ${id}`} ×
            </button>
          </li>
        ))}
      </ul>
    </div>
  )
}

function TrainerForm({ initial }: { initial: TrainerProfile | null }) {
  const queryClient = useQueryClient()
  const languages = useLanguages()
  const [presentation, setPresentation] = useState(initial?.presentation ?? '')
  const [experience, setExperience] = useState(initial?.teaching_experience ?? '')
  const [years, setYears] = useState(initial?.teaching_years?.toString() ?? '')
  const [formats, setFormats] = useState<TrainingFormat[]>(initial?.training_formats ?? [])
  const [availability, setAvailability] = useState(initial?.availability ?? '')
  const [price, setPrice] = useState(initial?.indicative_price?.toString() ?? '')
  const [domains, setDomains] = useState<Id[]>(initial?.domains_of_training ?? [])
  const [languageIds, setLanguageIds] = useState<Id[]>(initial?.languages ?? [])
  const save = useMutation({
    mutationFn: () =>
      trainerApi.save(Boolean(initial), {
        presentation,
        teaching_experience: experience,
        teaching_years: optionalNumber(years),
        training_formats: formats,
        availability,
        indicative_price: optionalNumber(price),
        domains_of_training: domains,
        languages: languageIds,
      }),
    onSuccess: (saved) => queryClient.setQueryData(KEY, saved),
  })

  const toggle = <T,>(list: T[], value: T) => (list.includes(value) ? list.filter((v) => v !== value) : [...list, value])

  return (
    <form
      className="space-y-5"
      onSubmit={(event) => {
        event.preventDefault()
        save.mutate()
      }}
    >
      {save.isSuccess && <FormAlert tone="success">Profil formateur enregistré.</FormAlert>}
      {save.isError && (
        <FormAlert tone="error">{save.error instanceof ApiError ? save.error.message : 'Enregistrement impossible.'}</FormAlert>
      )}
      <Field label="Présentation" optional>
        {({ inputId }) => <TextArea id={inputId} rows={4} maxLength={3000} value={presentation} onChange={(e) => setPresentation(e.target.value)} />}
      </Field>
      <div className="space-y-1">
        <span className="text-sm font-medium">Domaines de formation</span>
        <DomainPicker
          selected={domains}
          onChange={setDomains}
          initialNames={Object.fromEntries((initial?.domains_detail ?? []).map((d) => [d.id, d.name]))}
        />
      </div>
      <Field label="Expérience pédagogique" optional>
        {({ inputId }) => <TextArea id={inputId} rows={3} maxLength={1500} value={experience} onChange={(e) => setExperience(e.target.value)} />}
      </Field>
      <div className="grid gap-5 sm:grid-cols-2">
        <Field label="Années d’enseignement" optional>
          {({ inputId }) => <TextInput id={inputId} type="number" min={0} max={60} value={years} onChange={(e) => setYears(e.target.value)} />}
        </Field>
        <Field label="Tarif indicatif (FCFA)" optional>
          {({ inputId }) => <TextInput id={inputId} type="number" min={0} value={price} onChange={(e) => setPrice(e.target.value)} />}
        </Field>
      </div>
      <fieldset>
        <legend className="mb-1 text-sm font-medium">Formats proposés</legend>
        <div className="flex flex-wrap gap-x-6">
          {TRAINING_FORMATS.map((format) => (
            <Checkbox
              key={format.value}
              label={format.label}
              checked={formats.includes(format.value)}
              onChange={() => setFormats((current) => toggle(current, format.value))}
            />
          ))}
        </div>
      </fieldset>
      <fieldset>
        <legend className="mb-1 text-sm font-medium">Langues d’enseignement</legend>
        <div className="grid gap-x-6 sm:grid-cols-3">
          {languages.data?.map((language) => (
            <Checkbox
              key={language.id}
              label={language.name}
              checked={languageIds.includes(language.id)}
              onChange={() => setLanguageIds((current) => toggle(current, language.id))}
            />
          ))}
        </div>
      </fieldset>
      <Field label="Disponibilité" optional hint="Ex. Week-ends, soirées.">
        {({ inputId, describedBy }) => (
          <TextInput id={inputId} aria-describedby={describedBy} maxLength={200} value={availability} onChange={(e) => setAvailability(e.target.value)} />
        )}
      </Field>
      <Button type="submit" size="lg" disabled={save.isPending}>
        {save.isPending ? 'Enregistrement…' : initial ? 'Enregistrer' : 'Créer mon profil formateur'}
      </Button>
    </form>
  )
}

export function TrainerProfilePage() {
  const { user } = useAuth()
  const isTrainer = Boolean(user?.roles.some((role) => role.code === 'TRAINER'))
  const profile = useQuery({ queryKey: KEY, queryFn: trainerApi.me, enabled: isTrainer })

  return (
    <Container className="max-w-3xl space-y-6 py-8">
      <div className="flex items-center gap-3">
        <Presentation aria-hidden="true" className="size-7 text-primary-700" />
        <div>
          <p className="text-sm font-medium text-accent-700">Espace formateur</p>
          <h1 className="text-2xl font-bold text-primary-900">Mon profil formateur</h1>
        </div>
      </div>
      {!isTrainer ? (
        <Card className="space-y-3">
          <p className="text-muted">Activez d’abord le rôle « Formateur indépendant » depuis votre espace personnel.</p>
          <ButtonLink to={paths.dashboard}>Aller à mon espace</ButtonLink>
        </Card>
      ) : profile.isPending ? (
        <p className="text-muted">Chargement…</p>
      ) : profile.isError ? (
        <FormAlert tone="error">Impossible de charger votre profil formateur.</FormAlert>
      ) : (
        <Card>
          <p className="mb-4 text-sm text-muted">
            La publication de formations et le suivi des apprenants arriveront dans la phase « Formations ».
          </p>
          <TrainerForm initial={profile.data} />
        </Card>
      )}
    </Container>
  )
}
