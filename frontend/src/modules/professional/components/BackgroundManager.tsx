import { FileDown, FileUp, Pencil, Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { z } from 'zod'
import { Badge } from '../../../components/ui/Badge'
import { Button } from '../../../components/ui/Button'
import { Checkbox, Field, FormAlert, TextArea, TextInput } from '../../../components/ui/Form'
import { useZodForm } from '../../../hooks/useZodForm'
import { ApiError } from '../../../services/api'
import type { Experience, Qualification } from '../../../types/profile'
import { formatMonthYear } from '../../../utils/format'
import { applyApiErrors } from '../../auth/formErrors'
import { professionalApi } from '../api'
import { useCollection } from '../useCollection'

const today = () => new Date().toISOString().slice(0, 10)

const experienceSchema = z
  .object({
    position: z.string().trim().min(2, 'Indiquez le poste ou l’activité.').max(120),
    organization: z.string().trim().max(120),
    start_date: z.string().min(1, 'La date de début est obligatoire.'),
    end_date: z.string(),
    is_current: z.boolean(),
    location_text: z.string().trim().max(120),
    description: z.string().trim().max(1500),
  })
  .refine((v) => v.start_date <= today(), { path: ['start_date'], message: 'La date de début ne peut pas être dans le futur.' })
  .refine((v) => v.is_current || !v.end_date || v.end_date >= v.start_date, {
    path: ['end_date'],
    message: 'La date de fin doit suivre la date de début.',
  })
type ExperienceValues = z.infer<typeof experienceSchema>

const qualificationSchema = z
  .object({
    title: z.string().trim().min(2, 'Indiquez l’intitulé.').max(150),
    issuing_organization: z.string().trim().max(150),
    issue_date: z.string(),
    expiry_date: z.string(),
    description: z.string().trim().max(1000),
  })
  .refine((v) => !v.issue_date || !v.expiry_date || v.expiry_date >= v.issue_date, {
    path: ['expiry_date'],
    message: 'La date d’expiration doit suivre la date d’obtention.',
  })
type QualificationValues = z.infer<typeof qualificationSchema>

const nullable = (value: string) => (value ? value : null)

function ExperienceForm({ initial, onDone }: { initial?: Experience; onDone: () => void }) {
  const { create, update } = useCollection<Experience>('experiences', professionalApi.experiences)
  const [error, setError] = useState<string | null>(null)
  const { register, handleSubmit, watch, setError: setFieldError, formState } = useZodForm<ExperienceValues>(experienceSchema, {
    defaultValues: {
      position: initial?.position ?? '',
      organization: initial?.organization ?? '',
      start_date: initial?.start_date ?? '',
      end_date: initial?.end_date ?? '',
      is_current: initial?.is_current ?? false,
      location_text: initial?.location_text ?? '',
      description: initial?.description ?? '',
    },
  })
  const isCurrent = watch('is_current')
  const errors = formState.errors

  const onSubmit = handleSubmit(async (values) => {
    setError(null)
    const payload = { ...values, end_date: values.is_current ? null : nullable(values.end_date) }
    try {
      if (initial) await update.mutateAsync({ id: initial.id, payload })
      else await create.mutateAsync(payload)
      onDone()
    } catch (exc) {
      setError(applyApiErrors(exc, setFieldError, {}, Object.keys(payload)))
    }
  })

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-4 rounded-2xl bg-sand-50 p-4" aria-label="Expérience">
      {error && <FormAlert tone="error">{error}</FormAlert>}
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Poste ou activité" error={errors.position?.message}>
          {({ inputId, invalid }) => <TextInput {...register('position')} id={inputId} aria-invalid={invalid} />}
        </Field>
        <Field label="Structure ou client" optional error={errors.organization?.message}>
          {({ inputId }) => <TextInput {...register('organization')} id={inputId} />}
        </Field>
        <Field label="Début" error={errors.start_date?.message}>
          {({ inputId, invalid }) => <TextInput {...register('start_date')} id={inputId} type="date" max={today()} aria-invalid={invalid} />}
        </Field>
        <Field label="Fin" optional error={errors.end_date?.message}>
          {({ inputId, invalid }) => (
            <TextInput {...register('end_date')} id={inputId} type="date" disabled={isCurrent} aria-invalid={invalid} />
          )}
        </Field>
      </div>
      <Checkbox {...register('is_current')} label="J’occupe toujours ce poste" />
      <Field label="Lieu" optional>
        {({ inputId }) => <TextInput {...register('location_text')} id={inputId} placeholder="Ex. Lomé" />}
      </Field>
      <Field label="Description" optional error={errors.description?.message}>
        {({ inputId }) => <TextArea {...register('description')} id={inputId} rows={3} />}
      </Field>
      <div className="flex gap-2">
        <Button type="submit" disabled={formState.isSubmitting}>
          {formState.isSubmitting ? 'Enregistrement…' : 'Enregistrer'}
        </Button>
        <Button variant="ghost" onClick={onDone}>
          Annuler
        </Button>
      </div>
    </form>
  )
}

function QualificationForm({ initial, onDone }: { initial?: Qualification; onDone: () => void }) {
  const { create, update } = useCollection<Qualification>('qualifications', professionalApi.qualifications)
  const [error, setError] = useState<string | null>(null)
  const { register, handleSubmit, setError: setFieldError, formState } = useZodForm<QualificationValues>(
    qualificationSchema,
    {
      defaultValues: {
        title: initial?.title ?? '',
        issuing_organization: initial?.issuing_organization ?? '',
        issue_date: initial?.issue_date ?? '',
        expiry_date: initial?.expiry_date ?? '',
        description: initial?.description ?? '',
      },
    },
  )
  const errors = formState.errors

  const onSubmit = handleSubmit(async (values) => {
    setError(null)
    const payload = { ...values, issue_date: nullable(values.issue_date), expiry_date: nullable(values.expiry_date) }
    try {
      if (initial) await update.mutateAsync({ id: initial.id, payload })
      else await create.mutateAsync(payload)
      onDone()
    } catch (exc) {
      setError(applyApiErrors(exc, setFieldError, {}, Object.keys(payload)))
    }
  })

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-4 rounded-2xl bg-sand-50 p-4" aria-label="Qualification">
      {error && <FormAlert tone="error">{error}</FormAlert>}
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Intitulé (diplôme, certificat, apprentissage…)" error={errors.title?.message}>
          {({ inputId, invalid }) => <TextInput {...register('title')} id={inputId} aria-invalid={invalid} />}
        </Field>
        <Field label="Organisme" optional>
          {({ inputId }) => <TextInput {...register('issuing_organization')} id={inputId} />}
        </Field>
        <Field label="Date d’obtention" optional>
          {({ inputId }) => <TextInput {...register('issue_date')} id={inputId} type="date" />}
        </Field>
        <Field label="Date d’expiration" optional error={errors.expiry_date?.message}>
          {({ inputId, invalid }) => <TextInput {...register('expiry_date')} id={inputId} type="date" aria-invalid={invalid} />}
        </Field>
      </div>
      <Field label="Description" optional>
        {({ inputId }) => <TextArea {...register('description')} id={inputId} rows={2} />}
      </Field>
      <div className="flex gap-2">
        <Button type="submit" disabled={formState.isSubmitting}>
          {formState.isSubmitting ? 'Enregistrement…' : 'Enregistrer'}
        </Button>
        <Button variant="ghost" onClick={onDone}>
          Annuler
        </Button>
      </div>
    </form>
  )
}

function QualificationDocument({ qualification, onChange }: { qualification: Qualification; onChange: () => void }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const run = async (action: () => Promise<unknown>) => {
    setBusy(true)
    setError(null)
    try {
      await action()
      onChange()
    } catch (exc) {
      setError(exc instanceof ApiError ? (exc.fields?.file?.join(' ') ?? exc.message) : 'Opération impossible.')
    } finally {
      setBusy(false)
    }
  }

  const download = () =>
    run(async () => {
      const blob = await professionalApi.downloadQualificationDocument(qualification.id)
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = qualification.document_name || 'justificatif'
      link.click()
      URL.revokeObjectURL(url)
    })

  return (
    <div className="mt-2 space-y-1">
      <div className="flex flex-wrap items-center gap-2 text-sm">
        {qualification.has_document ? (
          <>
            <span className="text-muted">Justificatif privé : {qualification.document_name}</span>
            <Button variant="ghost" className="min-h-9 px-2" disabled={busy} onClick={download}>
              <FileDown aria-hidden="true" className="size-4" />
              Télécharger
            </Button>
            <Button
              variant="ghost"
              className="min-h-9 px-2"
              disabled={busy}
              onClick={() => run(() => professionalApi.removeQualificationDocument(qualification.id))}
            >
              Retirer
            </Button>
          </>
        ) : (
          <label className="inline-flex min-h-9 cursor-pointer items-center gap-2 rounded-xl border border-line bg-white px-3 font-medium hover:bg-sand-100">
            <FileUp aria-hidden="true" className="size-4" />
            Joindre un justificatif (PDF, JPG, PNG)
            <input
              type="file"
              accept="application/pdf,image/jpeg,image/png"
              className="sr-only"
              aria-label={`Justificatif pour ${qualification.title}`}
              onChange={(event) => {
                const file = event.target.files?.[0]
                if (file) void run(() => professionalApi.uploadQualificationDocument(qualification.id, file))
              }}
            />
          </label>
        )}
      </div>
      <p className="text-xs text-muted">
        Le justificatif reste privé (visible par vous et l’administration). Il ne rend pas la qualification « vérifiée ».
      </p>
      {error && (
        <p role="alert" className="text-sm text-danger">
          {error}
        </p>
      )}
    </div>
  )
}

export function BackgroundManager() {
  const experiences = useCollection<Experience>('experiences', professionalApi.experiences)
  const qualifications = useCollection<Qualification>('qualifications', professionalApi.qualifications)
  const [editing, setEditing] = useState<string | null>(null)

  const confirmDelete = (label: string, action: () => void) => {
    if (window.confirm(`Supprimer « ${label} » ?`)) action()
  }

  return (
    <div className="space-y-8">
      <section className="space-y-3" aria-labelledby="experiences-title">
        <div className="flex items-center justify-between gap-2">
          <h3 id="experiences-title" className="font-semibold">
            Expériences
          </h3>
          {editing !== 'experience-new' && (
            <Button variant="secondary" className="min-h-10" onClick={() => setEditing('experience-new')}>
              <Plus aria-hidden="true" className="size-4" />
              Ajouter une expérience
            </Button>
          )}
        </div>
        {editing === 'experience-new' && <ExperienceForm onDone={() => setEditing(null)} />}
        {experiences.query.data?.length === 0 && editing !== 'experience-new' && (
          <p className="text-sm text-muted">Aucune expérience renseignée.</p>
        )}
        <ul className="space-y-2">
          {experiences.query.data?.map((experience) =>
            editing === `experience-${experience.id}` ? (
              <li key={experience.id}>
                <ExperienceForm initial={experience} onDone={() => setEditing(null)} />
              </li>
            ) : (
              <li key={experience.id} className="flex items-start justify-between gap-3 rounded-2xl border border-line bg-white p-3">
                <div>
                  <p className="font-medium">{experience.position}</p>
                  <p className="text-sm text-muted">
                    {[experience.organization, experience.location_label].filter(Boolean).join(' · ')}
                  </p>
                  <p className="text-xs text-muted">
                    {formatMonthYear(experience.start_date)} –{' '}
                    {experience.is_current ? 'aujourd’hui' : formatMonthYear(experience.end_date) || '…'}
                  </p>
                </div>
                <div className="flex gap-1">
                  <Button variant="ghost" className="min-h-9 px-2" aria-label={`Modifier ${experience.position}`} onClick={() => setEditing(`experience-${experience.id}`)}>
                    <Pencil aria-hidden="true" className="size-4" />
                  </Button>
                  <Button
                    variant="ghost"
                    className="min-h-9 px-2"
                    aria-label={`Supprimer ${experience.position}`}
                    onClick={() => confirmDelete(experience.position, () => experiences.remove.mutate(experience.id))}
                  >
                    <Trash2 aria-hidden="true" className="size-4" />
                  </Button>
                </div>
              </li>
            ),
          )}
        </ul>
      </section>

      <section className="space-y-3" aria-labelledby="qualifications-title">
        <div className="flex items-center justify-between gap-2">
          <h3 id="qualifications-title" className="font-semibold">
            Formations et qualifications
          </h3>
          {editing !== 'qualification-new' && (
            <Button variant="secondary" className="min-h-10" onClick={() => setEditing('qualification-new')}>
              <Plus aria-hidden="true" className="size-4" />
              Ajouter une qualification
            </Button>
          )}
        </div>
        {editing === 'qualification-new' && <QualificationForm onDone={() => setEditing(null)} />}
        {qualifications.query.data?.length === 0 && editing !== 'qualification-new' && (
          <p className="text-sm text-muted">Aucune qualification renseignée.</p>
        )}
        <ul className="space-y-2">
          {qualifications.query.data?.map((qualification) =>
            editing === `qualification-${qualification.id}` ? (
              <li key={qualification.id}>
                <QualificationForm initial={qualification} onDone={() => setEditing(null)} />
              </li>
            ) : (
              <li key={qualification.id} className="rounded-2xl border border-line bg-white p-3">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="font-medium">{qualification.title}</p>
                    <p className="text-sm text-muted">
                      {[qualification.issuing_organization, formatMonthYear(qualification.issue_date)].filter(Boolean).join(' · ')}
                    </p>
                    <Badge tone={qualification.verification_status === 'VERIFIED' ? 'success' : 'neutral'} className="mt-1">
                      {qualification.verification_status_label}
                    </Badge>
                  </div>
                  <div className="flex gap-1">
                    <Button variant="ghost" className="min-h-9 px-2" aria-label={`Modifier ${qualification.title}`} onClick={() => setEditing(`qualification-${qualification.id}`)}>
                      <Pencil aria-hidden="true" className="size-4" />
                    </Button>
                    <Button
                      variant="ghost"
                      className="min-h-9 px-2"
                      aria-label={`Supprimer ${qualification.title}`}
                      onClick={() => confirmDelete(qualification.title, () => qualifications.remove.mutate(qualification.id))}
                    >
                      <Trash2 aria-hidden="true" className="size-4" />
                    </Button>
                  </div>
                </div>
                <QualificationDocument qualification={qualification} onChange={() => void qualifications.query.refetch()} />
              </li>
            ),
          )}
        </ul>
      </section>
    </div>
  )
}
