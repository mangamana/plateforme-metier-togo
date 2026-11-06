import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useNavigate, useParams, useSearchParams } from 'react-router'
import { z } from 'zod'
import { ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { Checkbox, Field, FormAlert, SelectInput, TextArea, TextInput } from '../../../components/ui/Form'
import { useZodForm } from '../../../hooks/useZodForm'
import { paths } from '../../../routes/paths'
import type { ManagedOpportunity } from '../../../types/jobs'
import { optionalNumber } from '../../../utils/format'
import { applyApiErrors } from '../../auth/formErrors'
import { LocationCascade } from '../../referentials/LocationCascade'
import { useCategories, useProfessions } from '../../referentials/api'
import { SkillPicker } from '../../training/pages/TrainingFormPage'
import { jobsApi, useManagedOffer, type OfferPayload } from '../api'
import { EXPERIENCES, JOB_TYPES, MISSION_TYPES, PERIODS, WORK_MODES } from '../labels'
import { jobLinks } from '../links'

const today = () => new Date().toISOString().slice(0, 10)
const amount = z.string().trim().refine((v) => v === '' || /^\d{1,9}$/.test(v), 'Saisissez un nombre entier, sans espaces.')

const schema = z
  .object({
    opportunity_type: z.string().min(1),
    title: z.string().trim().min(5, 'Le titre doit comporter au moins 5 caractères.').max(160),
    description: z.string().trim().max(6000),
    category: z.string().min(1, 'Choisissez une catégorie.'),
    profession: z.string(),
    positions: z.string().trim().regex(/^[1-9]\d{0,2}$/, 'Indiquez au moins 1 poste.'),
    experience: z.string(),
    qualifications: z.string().trim().max(1500),
    compensation_min: amount,
    compensation_max: amount,
    compensation_period: z.string(),
    work_period: z.string().trim().max(200),
    start_date: z.string(),
    end_date: z.string(),
    start_time: z.string(),
    end_time: z.string(),
    estimated_duration: z.string().trim().max(80),
    application_deadline: z.string().refine((v) => v === '' || v >= today(), 'La date ne peut pas être dans le passé.'),
    work_mode: z.string(),
    locality_details: z.string().trim().max(120),
    address_details: z.string().trim().max(255),
    conditions: z.string().trim().max(2000),
    selection_process: z.string().trim().max(1500),
  })
  .refine((v) => v.compensation_min === '' || v.compensation_max === '' || Number(v.compensation_min) <= Number(v.compensation_max), {
    path: ['compensation_max'],
    message: 'Le maximum doit être supérieur au minimum.',
  })
  .refine((v) => !v.start_date || !v.end_date || v.end_date >= v.start_date, { path: ['end_date'], message: 'La date de fin doit suivre la date de début.' })

type Values = z.infer<typeof schema>

function toValues(offer: ManagedOpportunity | undefined, defaultType: string): Values {
  return {
    opportunity_type: offer?.opportunity_type ?? defaultType,
    title: offer?.title ?? '',
    description: offer?.description ?? '',
    category: offer ? String(offer.category.id) : '',
    profession: offer?.profession ? String(offer.profession.id) : '',
    positions: offer ? String(offer.positions) : '1',
    experience: offer?.experience ?? 'NONE',
    qualifications: offer?.qualifications ?? '',
    compensation_min: offer?.compensation.min != null ? String(offer.compensation.min) : '',
    compensation_max: offer?.compensation.max != null ? String(offer.compensation.max) : '',
    compensation_period: offer?.compensation.period ?? 'TO_DISCUSS',
    work_period: offer?.work_period ?? '',
    start_date: offer?.start_date ?? '',
    end_date: offer?.end_date ?? '',
    start_time: offer?.start_time?.slice(0, 5) ?? '',
    end_time: offer?.end_time?.slice(0, 5) ?? '',
    estimated_duration: offer?.estimated_duration ?? '',
    application_deadline: offer?.application_deadline ?? '',
    work_mode: offer?.work_mode ?? 'IN_PERSON',
    locality_details: offer?.locality_details ?? '',
    address_details: offer?.address_details ?? '',
    conditions: offer?.conditions ?? '',
    selection_process: offer?.selection_process ?? '',
  }
}

export function OfferFormPage() {
  const { id } = useParams()
  const existing = useManagedOffer(id)
  if (id && existing.isPending) return <LoadingState />
  if (id && existing.isError) return <Container className="py-8"><ErrorState error={existing.error} onRetry={() => existing.refetch()} /></Container>
  return <OfferForm offer={existing.data} />
}

function OfferForm({ offer }: { offer?: ManagedOpportunity }) {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [params] = useSearchParams()
  const mission = offer ? offer.kind === 'MISSION' : params.get('famille') === 'mission'
  const types = mission ? MISSION_TYPES : JOB_TYPES
  const form = useZodForm(schema, { defaultValues: toValues(offer, types[0].value) })
  const { register, handleSubmit, watch, setValue, setError, formState } = form
  const { errors } = formState
  const [skills, setSkills] = useState<{ id: number; name: string }[]>(offer?.skills_detail ?? [])
  const [location, setLocation] = useState<number | null>(offer?.location ?? null)
  const [urgent, setUrgent] = useState(offer?.is_urgent ?? false)
  const [asOrganization, setAsOrganization] = useState(false)
  const [globalError, setGlobalError] = useState<string | null>(null)
  const category = watch('category')
  const profession = watch('profession')
  const type = watch('opportunity_type')
  const categories = useCategories()
  const professions = useProfessions(category ? Number(category) : null)

  const save = useMutation({
    mutationFn: (values: Values) => {
      const payload: OfferPayload = {
        opportunity_type: values.opportunity_type,
        title: values.title,
        description: values.description,
        category: Number(values.category),
        profession: values.profession ? Number(values.profession) : null,
        skills: skills.map((s) => s.id),
        positions: Number(values.positions),
        experience: values.experience,
        qualifications: values.qualifications,
        compensation_min: optionalNumber(values.compensation_min),
        compensation_max: optionalNumber(values.compensation_max),
        compensation_period: values.compensation_period,
        work_period: values.work_period,
        start_date: values.start_date || null,
        end_date: values.end_date || null,
        start_time: values.start_time || null,
        end_time: values.end_time || null,
        estimated_duration: values.estimated_duration,
        application_deadline: values.application_deadline || null,
        work_mode: values.work_mode,
        location,
        locality_details: values.locality_details,
        address_details: values.address_details,
        conditions: values.conditions,
        selection_process: values.selection_process,
        is_urgent: urgent,
      }
      return offer ? jobsApi.update(offer.id, payload) : jobsApi.create({ ...payload, as_organization: asOrganization })
    },
    onSuccess: async (saved) => {
      await queryClient.invalidateQueries({ queryKey: ['jobs'] })
      navigate(jobLinks.manage(saved.id))
    },
    onError: (error) => setGlobalError(applyApiErrors(error, setError, {}, ['title', 'description', 'category', 'profession', 'positions', 'opportunity_type', 'start_date', 'end_date', 'application_deadline', 'compensation_min', 'compensation_max'])),
  })

  const text = (name: keyof Values, label: string, props: { optional?: boolean; hint?: string; type?: string; numeric?: boolean } = {}) => (
    <Field label={label} optional={props.optional} hint={props.hint} error={errors[name]?.message}>
      {({ inputId, describedBy, invalid }) => <TextInput id={inputId} type={props.type} inputMode={props.numeric ? 'numeric' : undefined} aria-describedby={describedBy} aria-invalid={invalid} {...register(name)} />}
    </Field>
  )
  const area = (name: keyof Values, label: string, rows: number, props: { optional?: boolean; hint?: string } = {}) => (
    <Field label={label} optional={props.optional} hint={props.hint} error={errors[name]?.message}>
      {({ inputId, describedBy, invalid }) => <TextArea id={inputId} rows={rows} aria-describedby={describedBy} aria-invalid={invalid} {...register(name)} />}
    </Field>
  )

  return (
    <Container className="max-w-3xl space-y-6 py-8">
      <div>
        <ButtonLink to={offer ? jobLinks.manage(offer.id) : paths.recruiterSpace} variant="ghost" className="-ml-3">← Retour</ButtonLink>
        <h1 className="text-2xl font-bold text-primary-900">{offer ? 'Modifier l’offre' : mission ? 'Publier une mission' : 'Publier une offre d’emploi'}</h1>
        <p className="text-sm text-muted">
          {mission
            ? 'Ouvert à tous les utilisateurs dont le téléphone est vérifié.'
            : 'Réservé aux comptes disposant du rôle « Entreprise / recruteur » (validé par l’administration).'}{' '}
          Un brouillon incomplet peut être enregistré : les informations obligatoires ne sont exigées qu’à la publication.
        </p>
      </div>
      <form noValidate onSubmit={handleSubmit((values) => { setGlobalError(null); save.mutate(values) })} className="space-y-5">
        <Card className="space-y-4">
          <h2 className="text-lg font-semibold text-primary-900">Présentation</h2>
          <Field label="Type">
            {({ inputId }) => <SelectInput id={inputId} disabled={Boolean(offer?.applications_total)} {...register('opportunity_type')}>{types.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}</SelectInput>}
          </Field>
          {(type === 'INTERNSHIP' || type === 'APPRENTICESHIP') && (
            <FormAlert tone="info">Un stage ou un apprentissage s’inscrit dans un cadre de formation et obéit à des règles propres : il sera présenté comme tel, jamais comme un emploi ordinaire.</FormAlert>
          )}
          {!offer && <Checkbox label="Publier au nom de mon organisation" checked={asOrganization} onChange={(e) => setAsOrganization(e.target.checked)} />}
          {text('title', 'Titre')}
          {area('description', 'Description détaillée', 5, { hint: 'Au moins 50 caractères pour pouvoir publier.' })}
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Catégorie professionnelle" error={errors.category?.message}>
              {({ inputId, invalid }) => (
                <SelectInput id={inputId} aria-invalid={invalid} {...register('category', { onChange: () => { setValue('profession', ''); setSkills([]) } })}>
                  <option value="">Choisir…</option>
                  {categories.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
                </SelectInput>
              )}
            </Field>
            <Field label="Métier" optional>
              {({ inputId }) => (
                <SelectInput id={inputId} disabled={!category} {...register('profession')}>
                  <option value="">Tous les métiers</option>
                  {professions.data?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
                </SelectInput>
              )}
            </Field>
          </div>
          <SkillPicker professionId={profession ? Number(profession) : null} value={skills} onChange={setSkills} />
          {area('qualifications', 'Qualifications', 2, { optional: true })}
        </Card>

        <Card className="space-y-4">
          <h2 className="text-lg font-semibold text-primary-900">Conditions</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            {text('positions', mission ? 'Nombre de personnes nécessaires' : 'Nombre de postes', { numeric: true })}
            <Field label="Expérience demandée">{({ inputId }) => <SelectInput id={inputId} {...register('experience')}>{EXPERIENCES.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}</SelectInput>}</Field>
            {text('compensation_min', mission ? 'Budget minimum (FCFA)' : 'Rémunération minimum (FCFA)', { numeric: true, optional: true })}
            {text('compensation_max', mission ? 'Budget maximum (FCFA)' : 'Rémunération maximum (FCFA)', { numeric: true, optional: true })}
            <Field label="Période de la rémunération">{({ inputId }) => <SelectInput id={inputId} {...register('compensation_period')}>{PERIODS.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}</SelectInput>}</Field>
            <Field label="Modalité de travail">{({ inputId }) => <SelectInput id={inputId} {...register('work_mode')}>{WORK_MODES.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}</SelectInput>}</Field>
            {text('start_date', 'Date de début', { type: 'date', optional: true })}
            {text('end_date', 'Date de fin', { type: 'date', optional: true })}
            {mission && text('start_time', 'Heure de début', { type: 'time', optional: true })}
            {mission && text('end_time', 'Heure de fin', { type: 'time', optional: true })}
            {text('estimated_duration', 'Durée estimée', { optional: true })}
            {text('application_deadline', 'Date limite de candidature', { type: 'date', optional: true })}
          </div>
          {text('work_period', 'Période et rythme de travail', { optional: true })}
          {area('conditions', mission ? 'Conditions de réalisation' : 'Conditions de candidature', 3, { optional: true })}
          {area('selection_process', 'Modalités de sélection', 2, { optional: true })}
          <Checkbox label="Besoin urgent (affiché distinctement, sans modifier le classement)" checked={urgent} onChange={(e) => setUrgent(e.target.checked)} />
        </Card>

        <Card className="space-y-4">
          <h2 className="text-lg font-semibold text-primary-900">Lieu</h2>
          {offer?.location_label && <p className="text-sm text-muted">Localité actuelle : {offer.location_label}. Choisissez ci-dessous pour la changer.</p>}
          <LocationCascade onChange={(value) => setLocation(value ?? offer?.location ?? null)} />
          {text('locality_details', 'Quartier ou village', { optional: true })}
          {text('address_details', 'Adresse précise (privée)', { optional: true, hint: 'Visible uniquement des candidats que vous aurez acceptés.' })}
        </Card>

        {globalError && <FormAlert tone="error">{globalError}</FormAlert>}
        <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
          <ButtonLink to={offer ? jobLinks.manage(offer.id) : paths.recruiterSpace} variant="ghost">Annuler</ButtonLink>
          <Button type="submit" disabled={save.isPending}>{save.isPending ? 'Enregistrement…' : offer ? 'Enregistrer' : 'Enregistrer le brouillon'}</Button>
        </div>
      </form>
    </Container>
  )
}
