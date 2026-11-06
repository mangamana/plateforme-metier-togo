import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Paperclip, X } from 'lucide-react'
import { useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router'
import { ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { Field, FormAlert, SelectInput, TextArea, TextInput } from '../../../components/ui/Form'
import { useZodForm } from '../../../hooks/useZodForm'
import { paths } from '../../../routes/paths'
import { ApiError } from '../../../services/api'
import type { ClientRequest } from '../../../types/services'
import { optionalNumber } from '../../../utils/format'
import { applyApiErrors } from '../../auth/formErrors'
import {
  useCategories,
  usePrefectures,
  useCommunes,
  useProfessions,
  useRegions,
  useSpecialties,
} from '../../referentials/api'
import { requestsApi, type RequestPayload, useRequest } from '../api'
import { ClientGate } from '../components/ClientGate'
import { links } from '../links'
import { URGENCY_OPTIONS, formatFileSize } from '../labels'
import { requestSchema, type RequestFormValues } from '../schemas'

const MAX_FILES = 5
const FIELDS = ['title', 'description', 'category', 'profession', 'specialty', 'budget_min', 'budget_max', 'desired_date', 'urgency']

function toValues(request?: ClientRequest): RequestFormValues {
  return {
    title: request?.title ?? '',
    description: request?.description ?? '',
    category: request ? String(request.category.id) : '',
    profession: request?.profession ? String(request.profession.id) : '',
    specialty: request?.specialty ? String(request.specialty.id) : '',
    location_text: request?.location_text ?? '',
    address_details: request?.address_details ?? '',
    budget_min: request?.budget_min != null ? String(request.budget_min) : '',
    budget_max: request?.budget_max != null ? String(request.budget_max) : '',
    desired_date: request?.desired_date ?? '',
    urgency: request?.urgency ?? 'NORMAL',
  }
}

export function RequestFormPage() {
  const { id } = useParams()
  const existing = useRequest<ClientRequest>(id)
  return (
    <ClientGate>
      {id && existing.isPending && <LoadingState />}
      {id && existing.isError && (
        <Container className="py-8">
          <ErrorState error={existing.error} onRetry={() => existing.refetch()} />
        </Container>
      )}
      {(!id || existing.data) && <RequestForm request={existing.data} />}
    </ClientGate>
  )
}

function RequestForm({ request }: { request?: ClientRequest }) {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const editing = Boolean(request)
  const form = useZodForm(requestSchema, { defaultValues: toValues(request) })
  const { register, handleSubmit, watch, setValue, setError, formState } = form
  const { errors } = formState

  const [region, setRegion] = useState('')
  const [prefecture, setPrefecture] = useState('')
  const [commune, setCommune] = useState('')
  const [files, setFiles] = useState<File[]>([])
  const [globalError, setGlobalError] = useState<string | null>(null)
  const fileInput = useRef<HTMLInputElement>(null)

  const category = watch('category')
  const profession = watch('profession')
  const categories = useCategories()
  const professions = useProfessions(category ? Number(category) : null)
  const specialties = useSpecialties(profession ? Number(profession) : null)
  const regions = useRegions()
  const prefectures = usePrefectures(region ? Number(region) : null)
  const communes = useCommunes(prefecture ? Number(prefecture) : null)

  // Localité : la plus précise choisie ; sans nouvelle sélection, la localité actuelle est conservée.
  const chosenLocation = commune || prefecture || region
  const location = chosenLocation ? Number(chosenLocation) : (request?.location ?? null)

  const save = useMutation({
    mutationFn: async ({ values, publish }: { values: RequestFormValues; publish: boolean }) => {
      const payload: RequestPayload = {
        title: values.title,
        description: values.description,
        category: Number(values.category),
        profession: values.profession ? Number(values.profession) : null,
        specialty: values.specialty ? Number(values.specialty) : null,
        location,
        location_text: values.location_text,
        address_details: values.address_details,
        budget_min: optionalNumber(values.budget_min),
        budget_max: optionalNumber(values.budget_max),
        desired_date: values.desired_date || null,
        urgency: values.urgency,
      }
      const saved = request ? await requestsApi.update(request.id, payload) : await requestsApi.create(payload)
      for (const file of files) await requestsApi.upload(saved.id, file)
      if (publish) await requestsApi.action(saved.id, 'publish')
      return saved
    },
    onSuccess: async (saved) => {
      await queryClient.invalidateQueries({ queryKey: ['requests'] })
      navigate(links.requestDetail(saved.id))
    },
    onError: (error) => setGlobalError(applyApiErrors(error, setError, {}, FIELDS)),
  })

  const submit = (publish: boolean) =>
    handleSubmit((values) => {
      setGlobalError(null)
      save.mutate({ values, publish })
    })

  const canPublish = !request || request.status === 'DRAFT'
  const existingCount = request?.attachments.length ?? 0

  return (
    <Container className="max-w-3xl space-y-6 py-8">
      <div>
        <p className="text-sm font-medium text-accent-700">Espace client</p>
        <h1 className="text-2xl font-bold text-primary-900">{editing ? 'Modifier ma demande' : 'Nouvelle demande de service'}</h1>
        <p className="mt-1 text-sm text-muted">
          Décrivez précisément votre besoin. Votre téléphone et votre adresse précise ne sont jamais montrés aux
          professionnels avant que vous ayez choisi un prestataire.
        </p>
      </div>

      <form noValidate onSubmit={submit(false)} className="space-y-5">
        <Card className="space-y-4">
          <Field label="Titre de la demande" error={errors.title?.message}>
            {({ inputId, describedBy, invalid }) => (
              <TextInput id={inputId} aria-describedby={describedBy} aria-invalid={invalid} maxLength={160} {...register('title')} />
            )}
          </Field>
          <Field label="Description du besoin" error={errors.description?.message} hint="Matériaux, dimensions, contraintes, nombre de pièces…">
            {({ inputId, describedBy, invalid }) => (
              <TextArea id={inputId} rows={5} aria-describedby={describedBy} aria-invalid={invalid} {...register('description')} />
            )}
          </Field>
          <div className="grid gap-4 sm:grid-cols-3">
            <Field label="Catégorie" error={errors.category?.message}>
              {({ inputId, invalid }) => (
                <SelectInput
                  id={inputId}
                  aria-invalid={invalid}
                  {...register('category', {
                    onChange: () => {
                      setValue('profession', '')
                      setValue('specialty', '')
                    },
                  })}
                >
                  <option value="">Choisir…</option>
                  {categories.data?.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name}
                    </option>
                  ))}
                </SelectInput>
              )}
            </Field>
            <Field label="Métier" optional error={errors.profession?.message}>
              {({ inputId }) => (
                <SelectInput
                  id={inputId}
                  disabled={!category}
                  {...register('profession', { onChange: () => setValue('specialty', '') })}
                >
                  <option value="">Tous les métiers</option>
                  {professions.data?.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name}
                    </option>
                  ))}
                </SelectInput>
              )}
            </Field>
            <Field label="Spécialité" optional error={errors.specialty?.message}>
              {({ inputId }) => (
                <SelectInput id={inputId} disabled={!profession} {...register('specialty')}>
                  <option value="">Toutes</option>
                  {specialties.data?.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name}
                    </option>
                  ))}
                </SelectInput>
              )}
            </Field>
          </div>
        </Card>

        <Card className="space-y-4">
          <h2 className="text-lg font-semibold text-primary-900">Où ?</h2>
          {request?.location_label && (
            <p className="text-sm text-muted">Localité actuelle : {request.location_label}. Choisissez ci-dessous pour la changer.</p>
          )}
          <div className="grid gap-4 sm:grid-cols-3">
            <Field label="Région" optional>
              {({ inputId }) => (
                <SelectInput
                  id={inputId}
                  value={region}
                  onChange={(event) => {
                    setRegion(event.target.value)
                    setPrefecture('')
                    setCommune('')
                  }}
                >
                  <option value="">—</option>
                  {regions.data?.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name}
                    </option>
                  ))}
                </SelectInput>
              )}
            </Field>
            <Field label="Préfecture" optional>
              {({ inputId }) => (
                <SelectInput
                  id={inputId}
                  value={prefecture}
                  disabled={!region || (prefectures.data?.length ?? 0) === 0}
                  onChange={(event) => {
                    setPrefecture(event.target.value)
                    setCommune('')
                  }}
                >
                  <option value="">—</option>
                  {prefectures.data?.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name}
                    </option>
                  ))}
                </SelectInput>
              )}
            </Field>
            <Field label="Commune" optional>
              {({ inputId }) => (
                <SelectInput
                  id={inputId}
                  value={commune}
                  disabled={!prefecture || (communes.data?.length ?? 0) === 0}
                  onChange={(event) => setCommune(event.target.value)}
                >
                  <option value="">—</option>
                  {communes.data?.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name}
                    </option>
                  ))}
                </SelectInput>
              )}
            </Field>
          </div>
          <Field label="Quartier ou village" optional error={errors.location_text?.message}>
            {({ inputId }) => <TextInput id={inputId} maxLength={120} {...register('location_text')} />}
          </Field>
          <Field
            label="Adresse précise (privée)"
            optional
            error={errors.address_details?.message}
            hint="Visible uniquement par le prestataire que vous aurez retenu."
          >
            {({ inputId }) => <TextInput id={inputId} maxLength={255} {...register('address_details')} />}
          </Field>
        </Card>

        <Card className="space-y-4">
          <h2 className="text-lg font-semibold text-primary-900">Budget et délai</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Budget minimum (FCFA)" optional error={errors.budget_min?.message}>
              {({ inputId, invalid }) => <TextInput id={inputId} inputMode="numeric" aria-invalid={invalid} {...register('budget_min')} />}
            </Field>
            <Field label="Budget maximum (FCFA)" optional error={errors.budget_max?.message}>
              {({ inputId, invalid }) => <TextInput id={inputId} inputMode="numeric" aria-invalid={invalid} {...register('budget_max')} />}
            </Field>
            <Field label="Date souhaitée" optional error={errors.desired_date?.message}>
              {({ inputId, invalid }) => <TextInput id={inputId} type="date" aria-invalid={invalid} {...register('desired_date')} />}
            </Field>
            <Field label="Urgence">
              {({ inputId }) => (
                <SelectInput id={inputId} {...register('urgency')}>
                  {URGENCY_OPTIONS.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </SelectInput>
              )}
            </Field>
          </div>
        </Card>

        <Card className="space-y-3">
          <h2 className="text-lg font-semibold text-primary-900">Photos et documents</h2>
          <p className="text-sm text-muted">
            Images (JPG, PNG, WebP) ou PDF, {MAX_FILES} fichiers au maximum. Elles ne sont visibles que par les professionnels
            connectés.
          </p>
          {request?.attachments.map((attachment) => (
            <p key={attachment.id} className="text-sm">
              <Paperclip aria-hidden="true" className="mr-1 inline size-4" />
              {attachment.original_name} <span className="text-muted">(déjà jointe)</span>
            </p>
          ))}
          <ul className="space-y-1">
            {files.map((file, index) => (
              <li key={`${file.name}-${index}`} className="flex items-center justify-between rounded-xl bg-sand-50 px-3 py-1.5 text-sm">
                <span className="truncate">
                  {file.name} <span className="text-muted">({formatFileSize(file.size)})</span>
                </span>
                <button
                  type="button"
                  aria-label={`Retirer ${file.name}`}
                  onClick={() => setFiles(files.filter((_, i) => i !== index))}
                  className="flex size-9 items-center justify-center text-muted hover:text-danger"
                >
                  <X aria-hidden="true" className="size-4" />
                </button>
              </li>
            ))}
          </ul>
          <input
            ref={fileInput}
            type="file"
            multiple
            accept="image/jpeg,image/png,image/webp,application/pdf"
            className="sr-only"
            aria-label="Ajouter des fichiers"
            onChange={(event) => {
              const added = Array.from(event.target.files ?? [])
              setFiles([...files, ...added].slice(0, Math.max(0, MAX_FILES - existingCount)))
              event.target.value = ''
            }}
          />
          <Button variant="secondary" disabled={files.length + existingCount >= MAX_FILES} onClick={() => fileInput.current?.click()}>
            <Paperclip aria-hidden="true" className="size-4" />
            Ajouter un fichier
          </Button>
        </Card>

        {globalError && <FormAlert tone="error">{globalError}</FormAlert>}
        {save.isError && !globalError && (
          <FormAlert tone="error">{save.error instanceof ApiError ? save.error.message : 'Enregistrement impossible.'}</FormAlert>
        )}

        <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
          <ButtonLink to={request ? links.requestDetail(request.id) : paths.myRequests} variant="ghost">
            Annuler
          </ButtonLink>
          <Button type="submit" variant="secondary" disabled={save.isPending}>
            {save.isPending ? 'Enregistrement…' : canPublish ? 'Enregistrer en brouillon' : 'Enregistrer les modifications'}
          </Button>
          {canPublish && (
            <Button disabled={save.isPending} onClick={submit(true)}>
              Publier ma demande
            </Button>
          )}
        </div>
      </form>
    </Container>
  )
}
