import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Building2 } from 'lucide-react'
import { useState } from 'react'
import { z } from 'zod'
import { ImageUploadField } from '../../components/common/ImageUploadField'
import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { Card } from '../../components/ui/Card'
import { Container } from '../../components/ui/Container'
import { Field, FormAlert, SelectInput, TextArea, TextInput } from '../../components/ui/Form'
import { useZodForm } from '../../hooks/useZodForm'
import { ApiError, apiClient } from '../../services/api'
import type { Organization, OrganizationType } from '../../types/profile'
import { applyApiErrors } from '../auth/formErrors'
import { ORGANIZATION_TYPES } from '../professional/labels'
import { useRegions } from '../referentials/api'

const KEY = ['organization', 'me']

const organizationApi = {
  me: async (): Promise<Organization | null> => {
    try {
      return (await apiClient.get<Organization>('/organizations/me/')).data
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) return null
      throw error
    }
  },
  create: (payload: object) => apiClient.post<Organization>('/organizations/', payload).then((r) => r.data),
  update: (payload: object) => apiClient.patch<Organization>('/organizations/me/', payload).then((r) => r.data),
  uploadImage: (kind: 'logo' | 'cover', file: File) => {
    const data = new FormData()
    data.append('kind', kind)
    data.append('file', file)
    return apiClient.post<Organization>('/organizations/me/images/', data).then((r) => r.data)
  },
}

const schema = z.object({
  organization_name: z.string().trim().min(2, 'Le nom est obligatoire.').max(150),
  organization_type: z.enum(['TRAINING_CENTER', 'COMPANY', 'WORKSHOP', 'ASSOCIATION', 'COOPERATIVE', 'OTHER']),
  description: z.string().trim().max(3000),
  phone_number: z.string().trim().max(20),
  email: z
    .string()
    .trim()
    .refine((v) => v === '' || z.email().safeParse(v).success, 'Adresse e-mail invalide.'),
  website: z
    .string()
    .trim()
    .refine((v) => v === '' || /^https?:\/\/\S+\.\S+/.test(v), 'Adresse web invalide (commence par https://).'),
  address: z.string().trim().max(255),
  location: z.string(),
  locality_details: z.string().trim().max(120),
  registration_number: z.string().trim().max(60),
})
type Values = z.infer<typeof schema>
const FIELDS = Object.keys(schema.shape)

function OrganizationForm({ organization }: { organization: Organization | null }) {
  const queryClient = useQueryClient()
  const regions = useRegions()
  const [feedback, setFeedback] = useState<{ tone: 'success' | 'error'; text: string } | null>(null)
  const { register, handleSubmit, setError, formState } = useZodForm<Values>(schema, {
    defaultValues: {
      organization_name: organization?.organization_name ?? '',
      organization_type: (organization?.organization_type ?? 'WORKSHOP') as OrganizationType,
      description: organization?.description ?? '',
      phone_number: organization?.phone_number ?? '',
      email: organization?.email ?? '',
      website: organization?.website ?? '',
      address: organization?.address ?? '',
      location: organization?.location?.toString() ?? '',
      locality_details: organization?.locality_details ?? '',
      registration_number: organization?.registration_number ?? '',
    },
  })
  const errors = formState.errors

  const onSubmit = handleSubmit(async (values) => {
    setFeedback(null)
    const payload = { ...values, location: values.location ? Number(values.location) : null }
    try {
      const saved = organization ? await organizationApi.update(payload) : await organizationApi.create(payload)
      queryClient.setQueryData(KEY, saved)
      setFeedback({ tone: 'success', text: organization ? 'Informations enregistrées.' : 'Organisation créée.' })
    } catch (error) {
      const message = applyApiErrors(error, setError, {}, FIELDS)
      if (message) setFeedback({ tone: 'error', text: message })
    }
  })

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-5">
      {feedback && <FormAlert tone={feedback.tone}>{feedback.text}</FormAlert>}
      <div className="grid gap-5 sm:grid-cols-2">
        <Field label="Nom de l’organisation" error={errors.organization_name?.message}>
          {({ inputId, invalid }) => <TextInput {...register('organization_name')} id={inputId} aria-invalid={invalid} />}
        </Field>
        <Field label="Type" error={errors.organization_type?.message}>
          {({ inputId }) => (
            <SelectInput {...register('organization_type')} id={inputId}>
              {ORGANIZATION_TYPES.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </SelectInput>
          )}
        </Field>
      </div>
      <Field label="Description" optional error={errors.description?.message}>
        {({ inputId }) => <TextArea {...register('description')} id={inputId} rows={4} />}
      </Field>
      <fieldset className="grid gap-5 rounded-2xl border border-line p-4 sm:grid-cols-2">
        <legend className="px-1 text-sm font-semibold">Coordonnées publiques</legend>
        <Field label="Téléphone" optional error={errors.phone_number?.message}>
          {({ inputId, invalid }) => <TextInput {...register('phone_number')} id={inputId} type="tel" aria-invalid={invalid} />}
        </Field>
        <Field label="E-mail" optional error={errors.email?.message}>
          {({ inputId, invalid }) => <TextInput {...register('email')} id={inputId} type="email" aria-invalid={invalid} />}
        </Field>
        <Field label="Site web" optional error={errors.website?.message}>
          {({ inputId, invalid }) => <TextInput {...register('website')} id={inputId} type="url" placeholder="https://" aria-invalid={invalid} />}
        </Field>
        <Field label="Adresse" optional>
          {({ inputId }) => <TextInput {...register('address')} id={inputId} />}
        </Field>
      </fieldset>
      <div className="grid gap-5 sm:grid-cols-2">
        <Field label="Région" optional>
          {({ inputId }) => (
            <SelectInput {...register('location')} id={inputId}>
              <option value="">Choisir…</option>
              {regions.data?.map((region) => (
                <option key={region.id} value={region.id}>
                  {region.name}
                </option>
              ))}
            </SelectInput>
          )}
        </Field>
        <Field label="Ville, quartier ou village" optional>
          {({ inputId }) => <TextInput {...register('locality_details')} id={inputId} />}
        </Field>
      </div>
      <Field
        label="Numéro d’immatriculation (RCCM, agrément…)"
        optional
        hint="Déclaratif : il ne rend pas l’organisation « vérifiée »."
      >
        {({ inputId, describedBy }) => <TextInput {...register('registration_number')} id={inputId} aria-describedby={describedBy} />}
      </Field>
      <Button type="submit" size="lg" disabled={formState.isSubmitting}>
        {formState.isSubmitting ? 'Enregistrement…' : organization ? 'Enregistrer' : 'Créer mon organisation'}
      </Button>
    </form>
  )
}

export function OrganizationPage() {
  const queryClient = useQueryClient()
  const organization = useQuery({ queryKey: KEY, queryFn: organizationApi.me })
  const uploadImage = useMutation({
    mutationFn: ({ kind, file }: { kind: 'logo' | 'cover'; file: File }) => organizationApi.uploadImage(kind, file),
    onSuccess: (saved) => queryClient.setQueryData(KEY, saved),
  })

  return (
    <Container className="max-w-3xl space-y-6 py-8">
      <div className="flex items-center gap-3">
        <Building2 aria-hidden="true" className="size-7 text-primary-700" />
        <div>
          <p className="text-sm font-medium text-accent-700">Organisation</p>
          <h1 className="text-2xl font-bold text-primary-900">Mon organisation</h1>
        </div>
      </div>
      <p className="text-muted">
        Atelier, entreprise, centre de formation, association ou coopérative. La gestion de plusieurs membres arrivera dans une
        prochaine version.
      </p>
      {organization.isPending && <p className="text-muted">Chargement…</p>}
      {organization.isError && <FormAlert tone="error">Impossible de charger votre organisation.</FormAlert>}
      {organization.data !== undefined && !organization.isError && (
        <>
          {organization.data && (
            <Card className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="font-semibold">{organization.data.organization_name}</h2>
                <Badge tone={organization.data.verification_status === 'VERIFIED' ? 'success' : 'neutral'}>
                  {organization.data.verification_status_label}
                </Badge>
              </div>
              <div className="grid gap-6 sm:grid-cols-2">
                <ImageUploadField
                  label="Logo"
                  imageUrl={organization.data.logo_url}
                  onUpload={(file) => uploadImage.mutateAsync({ kind: 'logo', file })}
                />
                <ImageUploadField
                  label="Image de couverture"
                  shape="wide"
                  imageUrl={organization.data.cover_image_url}
                  onUpload={(file) => uploadImage.mutateAsync({ kind: 'cover', file })}
                />
              </div>
            </Card>
          )}
          <Card>
            {/* Pas de « key » liée à l'identifiant : le message de confirmation survit à la création. */}
            <OrganizationForm organization={organization.data} />
          </Card>
        </>
      )}
    </Container>
  )
}
