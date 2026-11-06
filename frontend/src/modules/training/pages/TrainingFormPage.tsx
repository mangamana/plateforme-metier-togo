import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { X } from 'lucide-react'
import { useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router'
import { z } from 'zod'
import { ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Badge } from '../../../components/ui/Badge'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { Checkbox, Field, FormAlert, SelectInput, TextArea, TextInput } from '../../../components/ui/Form'
import { useDebouncedValue } from '../../../hooks/useDebouncedValue'
import { useZodForm } from '../../../hooks/useZodForm'
import { paths } from '../../../routes/paths'
import type { ManagedTraining } from '../../../types/training'
import { optionalNumber } from '../../../utils/format'
import { applyApiErrors } from '../../auth/formErrors'
import { useAuth } from '../../auth/useAuth'
import { LocationCascade } from '../../referentials/LocationCascade'
import { referentialsApi, useCategories, useProfessions } from '../../referentials/api'
import { trainingApi, useManagedTraining, type TrainingPayload } from '../api'
import { TrainerGate } from '../components/TrainerGate'
import { LEVELS, MODALITIES, TRAINING_TYPES } from '../labels'
import { trainingLinks } from '../links'

const today = () => new Date().toISOString().slice(0, 10)
const amount = z.string().trim().refine((v) => v === '' || /^\d{1,9}$/.test(v), 'Saisissez un nombre entier, sans espaces.')

const schema = z
  .object({
    title: z.string().trim().min(5, 'Le titre doit comporter au moins 5 caractères.').max(160),
    description: z.string().trim().max(5000),
    category: z.string().min(1, 'Choisissez une catégorie.'),
    profession: z.string(),
    objectives: z.string().trim().max(3000),
    level: z.enum(['BEGINNER', 'INTERMEDIATE', 'ADVANCED']),
    prerequisites: z.string().trim().max(2000),
    duration_label: z.string().trim().max(60),
    duration_hours: amount,
    training_type: z.enum(['CLASSROOM', 'WORKSHOP', 'APPRENTICESHIP', 'INDIVIDUAL', 'GROUP', 'INTERNSHIP']),
    modality: z.enum(['IN_PERSON', 'ONLINE', 'HYBRID']),
    price: amount,
    capacity: amount,
    registration_deadline: z.string(),
    start_date: z.string(),
    end_date: z.string(),
    program: z.string().trim().max(8000),
    address: z.string().trim().max(255),
    locality_details: z.string().trim().max(120),
    conditions: z.string().trim().max(2000),
  })
  .refine((v) => !v.start_date || !v.end_date || v.end_date >= v.start_date, { path: ['end_date'], message: 'La date de fin doit suivre la date de début.' })
  .refine((v) => !v.registration_deadline || !v.start_date || v.registration_deadline <= v.start_date, {
    path: ['registration_deadline'],
    message: 'La date limite d’inscription doit précéder le début.',
  })
  .refine((v) => !v.start_date || v.start_date >= today(), { path: ['start_date'], message: 'La date de début ne peut pas être dans le passé.' })

type Values = z.infer<typeof schema>

function toValues(training?: ManagedTraining): Values {
  return {
    title: training?.title ?? '',
    description: training?.description ?? '',
    category: training ? String(training.category.id) : '',
    profession: training?.profession ? String(training.profession.id) : '',
    objectives: training?.objectives ?? '',
    level: training?.level ?? 'BEGINNER',
    prerequisites: training?.prerequisites ?? '',
    duration_label: training?.duration_label ?? '',
    duration_hours: training?.duration_hours ? String(training.duration_hours) : '',
    training_type: training?.training_type ?? 'GROUP',
    modality: training?.modality ?? 'IN_PERSON',
    price: training ? String(training.price) : '0',
    capacity: training ? String(training.capacity) : '',
    registration_deadline: training?.registration_deadline ?? '',
    start_date: training?.start_date ?? '',
    end_date: training?.end_date ?? '',
    program: training?.program ?? '',
    address: training?.address ?? '',
    locality_details: training?.locality_details ?? '',
    conditions: training?.conditions ?? '',
  }
}

type PickedSkill = { id: number; name: string }

export function SkillPicker({ professionId, value, onChange }: { professionId: number | null; value: PickedSkill[]; onChange: (skills: PickedSkill[]) => void }) {
  const [text, setText] = useState('')
  const term = useDebouncedValue(text.trim())
  const results = useQuery({
    queryKey: ['ref', 'skills-picker', term, professionId],
    queryFn: () => referentialsApi.skills(term, professionId ?? undefined),
    enabled: term.length >= 2 || professionId !== null,
  })
  const picked = new Set(value.map((skill) => skill.id))
  return (
    <div className="space-y-2">
      <Field label="Compétences enseignées" optional hint="Elles serviront à valider les compétences acquises par les apprenants.">
        {({ inputId }) => <TextInput id={inputId} type="search" value={text} placeholder="Rechercher une compétence…" onChange={(event) => setText(event.target.value)} />}
      </Field>
      <ul className="flex flex-wrap gap-1.5" aria-label="Compétences choisies">
        {value.map((skill) => (
          <li key={skill.id}>
            <Badge tone="accent" className="gap-1">
              {skill.name}
              <button type="button" aria-label={`Retirer ${skill.name}`} onClick={() => onChange(value.filter((item) => item.id !== skill.id))}>
                <X aria-hidden="true" className="size-3.5" />
              </button>
            </Badge>
          </li>
        ))}
      </ul>
      {results.data && results.data.length > 0 && (
        <ul className="flex flex-wrap gap-1.5" aria-label="Compétences proposées">
          {results.data.filter((skill) => !picked.has(skill.id)).slice(0, 12).map((skill) => (
            <li key={skill.id}>
              <Button variant="secondary" className="min-h-9 px-3 text-xs" onClick={() => onChange([...value, { id: skill.id, name: skill.name }])}>
                + {skill.name}
              </Button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export function TrainingFormPage() {
  const { id } = useParams()
  const existing = useManagedTraining(id)
  return (
    <TrainerGate>
      {id && existing.isPending && <LoadingState />}
      {id && existing.isError && <Container className="py-8"><ErrorState error={existing.error} onRetry={() => existing.refetch()} /></Container>}
      {(!id || existing.data) && <TrainingForm training={existing.data} />}
    </TrainerGate>
  )
}

function TrainingForm({ training }: { training?: ManagedTraining }) {
  const { user } = useAuth()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const form = useZodForm(schema, { defaultValues: toValues(training) })
  const { register, handleSubmit, watch, setValue, setError, formState } = form
  const { errors } = formState
  const [skills, setSkills] = useState<PickedSkill[]>(training?.skills_detail ?? [])
  const [location, setLocation] = useState<number | null>(training?.location ?? null)
  const [asCenter, setAsCenter] = useState(false)
  const [cover, setCover] = useState<File | null>(null)
  const [globalError, setGlobalError] = useState<string | null>(null)
  const fileInput = useRef<HTMLInputElement>(null)

  const category = watch('category')
  const profession = watch('profession')
  const categories = useCategories()
  const professions = useProfessions(category ? Number(category) : null)
  const isCenter = user?.roles.some((role) => role.code === 'TRAINING_CENTER')
  const locked = training?.status === 'IN_PROGRESS'

  const save = useMutation({
    mutationFn: async (values: Values) => {
      const payload: TrainingPayload = {
        title: values.title,
        description: values.description,
        category: Number(values.category),
        profession: values.profession ? Number(values.profession) : null,
        skills: skills.map((skill) => skill.id),
        objectives: values.objectives,
        level: values.level,
        prerequisites: values.prerequisites,
        duration_label: values.duration_label,
        duration_hours: optionalNumber(values.duration_hours),
        training_type: values.training_type,
        modality: values.modality,
        price: Number(values.price || 0),
        capacity: Number(values.capacity || 0),
        registration_deadline: values.registration_deadline || null,
        start_date: values.start_date || null,
        end_date: values.end_date || null,
        program: values.program,
        address: values.address,
        location,
        locality_details: values.locality_details,
        conditions: values.conditions,
      }
      const saved = training ? await trainingApi.update(training.id, payload) : await trainingApi.create({ ...payload, as_center: asCenter })
      if (cover) await trainingApi.uploadCover(saved.id, cover)
      return saved
    },
    onSuccess: async (saved) => {
      await queryClient.invalidateQueries({ queryKey: ['training'] })
      navigate(trainingLinks.manage(saved.id))
    },
    onError: (error) =>
      setGlobalError(applyApiErrors(error, setError, {}, ['title', 'description', 'category', 'profession', 'objectives', 'level', 'duration_hours', 'capacity', 'price', 'start_date', 'end_date', 'program', 'address'])),
  })

  const text = (name: keyof Values, label: string, props: { optional?: boolean; hint?: string; type?: string; numeric?: boolean } = {}) => (
    <Field label={label} optional={props.optional} hint={props.hint} error={errors[name]?.message}>
      {({ inputId, describedBy, invalid }) => (
        <TextInput id={inputId} type={props.type} inputMode={props.numeric ? 'numeric' : undefined} aria-describedby={describedBy} aria-invalid={invalid} disabled={locked && !['end_date', 'address', 'locality_details'].includes(name)} {...register(name)} />
      )}
    </Field>
  )
  const area = (name: keyof Values, label: string, rows: number, props: { optional?: boolean; hint?: string } = {}) => (
    <Field label={label} optional={props.optional} hint={props.hint} error={errors[name]?.message}>
      {({ inputId, describedBy, invalid }) => (
        <TextArea id={inputId} rows={rows} aria-describedby={describedBy} aria-invalid={invalid} disabled={locked && !['description', 'program', 'conditions'].includes(name)} {...register(name)} />
      )}
    </Field>
  )

  return (
    <Container className="max-w-3xl space-y-6 py-8">
      <div>
        <ButtonLink to={training ? trainingLinks.manage(training.id) : paths.trainerSpace} variant="ghost" className="-ml-3">← Retour</ButtonLink>
        <h1 className="text-2xl font-bold text-primary-900">{training ? 'Modifier la formation' : 'Créer une formation'}</h1>
        <p className="text-sm text-muted">Vous pouvez enregistrer un brouillon incomplet : les informations obligatoires ne sont exigées qu’à la publication.</p>
      </div>
      {locked && <FormAlert tone="info">Formation en cours : seuls la description, le programme, le lieu et la date de fin sont modifiables.</FormAlert>}

      <form noValidate onSubmit={handleSubmit((values) => { setGlobalError(null); save.mutate(values) })} className="space-y-5">
        <Card className="space-y-4">
          <h2 className="text-lg font-semibold text-primary-900">Présentation</h2>
          {isCenter && !training && (
            <Checkbox label="Publier au nom de mon centre de formation" checked={asCenter} onChange={(e) => setAsCenter(e.target.checked)} />
          )}
          {text('title', 'Titre de la formation')}
          {area('description', 'Description détaillée', 5, { hint: 'Au moins 50 caractères pour pouvoir publier.' })}
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Catégorie professionnelle" error={errors.category?.message}>
              {({ inputId, invalid }) => (
                <SelectInput id={inputId} aria-invalid={invalid} disabled={locked} {...register('category', { onChange: () => { setValue('profession', ''); setSkills([]) } })}>
                  <option value="">Choisir…</option>
                  {categories.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
                </SelectInput>
              )}
            </Field>
            <Field label="Métier" optional error={errors.profession?.message}>
              {({ inputId }) => (
                <SelectInput id={inputId} disabled={!category || locked} {...register('profession')}>
                  <option value="">Tous les métiers</option>
                  {professions.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
                </SelectInput>
              )}
            </Field>
          </div>
          <SkillPicker professionId={profession ? Number(profession) : null} value={skills} onChange={setSkills} />
          {area('objectives', 'Objectifs pédagogiques', 3)}
          {area('prerequisites', 'Prérequis', 2, { optional: true })}
        </Card>

        <Card className="space-y-4">
          <h2 className="text-lg font-semibold text-primary-900">Organisation</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Niveau requis">
              {({ inputId }) => <SelectInput id={inputId} disabled={locked} {...register('level')}>{LEVELS.map((l) => <option key={l.value} value={l.value}>{l.label}</option>)}</SelectInput>}
            </Field>
            <Field label="Type de formation">
              {({ inputId }) => <SelectInput id={inputId} disabled={locked} {...register('training_type')}>{TRAINING_TYPES.map((l) => <option key={l.value} value={l.value}>{l.label}</option>)}</SelectInput>}
            </Field>
            <Field label="Modalité">
              {({ inputId }) => <SelectInput id={inputId} disabled={locked} {...register('modality')}>{MODALITIES.map((l) => <option key={l.value} value={l.value}>{l.label}</option>)}</SelectInput>}
            </Field>
            {text('duration_label', 'Durée (ex. « 3 mois »)', { optional: true })}
            {text('duration_hours', 'Nombre d’heures', { numeric: true })}
            {text('capacity', 'Nombre de places', { numeric: true })}
            {text('price', 'Prix (FCFA, 0 = gratuit)', { numeric: true })}
            {text('registration_deadline', 'Date limite d’inscription', { type: 'date', optional: true })}
            {text('start_date', 'Date de début', { type: 'date' })}
            {text('end_date', 'Date de fin', { type: 'date' })}
          </div>
          {area('program', 'Programme détaillé', 6, { hint: '20 caractères minimum pour pouvoir publier. Vous pourrez ensuite créer des modules de suivi.' })}
          {area('conditions', 'Conditions d’inscription', 3, { optional: true })}
        </Card>

        <Card className="space-y-4">
          <h2 className="text-lg font-semibold text-primary-900">Lieu</h2>
          {training?.location_label && <p className="text-sm text-muted">Localité actuelle : {training.location_label}. Choisissez ci-dessous pour la changer.</p>}
          <LocationCascade onChange={(value) => setLocation(value ?? training?.location ?? null)} />
          {text('locality_details', 'Quartier ou village', { optional: true })}
          {text('address', 'Adresse ou lieu de la formation', { hint: 'Obligatoire pour une formation présentielle ou hybride.' })}
        </Card>

        <Card className="space-y-3">
          <h2 className="text-lg font-semibold text-primary-900">Image de présentation</h2>
          <input ref={fileInput} type="file" accept="image/jpeg,image/png,image/webp" className="sr-only" aria-label="Choisir une image" onChange={(e) => setCover(e.target.files?.[0] ?? null)} />
          <Button variant="secondary" onClick={() => fileInput.current?.click()}>{cover ? 'Changer l’image' : training?.cover_image ? 'Remplacer l’image' : 'Ajouter une image'}</Button>
          {cover && <p className="text-sm text-muted">{cover.name}</p>}
        </Card>

        {globalError && <FormAlert tone="error">{globalError}</FormAlert>}
        <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
          <ButtonLink to={training ? trainingLinks.manage(training.id) : paths.trainerSpace} variant="ghost">Annuler</ButtonLink>
          <Button type="submit" disabled={save.isPending}>{save.isPending ? 'Enregistrement…' : training ? 'Enregistrer les modifications' : 'Enregistrer le brouillon'}</Button>
        </div>
      </form>
    </Container>
  )
}
