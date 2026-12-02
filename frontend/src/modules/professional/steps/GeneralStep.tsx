import { useState } from 'react'
import { z } from 'zod'
import { ImageUploadField } from '../../../components/common/ImageUploadField'
import { Button } from '../../../components/ui/Button'
import { Field, FormAlert, TextArea, TextInput } from '../../../components/ui/Form'
import { useZodForm } from '../../../hooks/useZodForm'
import type { ProfessionalProfile } from '../../../types/profile'
import { optionalNumber } from '../../../utils/format'
import { applyApiErrors } from '../../auth/formErrors'
import { professionalApi } from '../api'
import { useProfileMutation } from '../useSaveProfile'

const schema = z.object({
  professional_title: z.string().trim().max(120, '120 caractères maximum.'),
  short_description: z.string().trim().max(200, '200 caractères maximum.'),
  biography: z.string().trim().max(3000, '3 000 caractères maximum.'),
  years_of_experience: z
    .string()
    .refine((v) => v === '' || (/^\d+$/.test(v) && Number(v) <= 70), 'Nombre d’années entre 0 et 70.'),
  phone_number_public: z.string().trim().max(20),
  whatsapp_number: z.string().trim().max(20),
  email_public: z
    .string()
    .trim()
    .refine((v) => v === '' || z.email().safeParse(v).success, 'Adresse e-mail invalide.'),
  website: z
    .string()
    .trim()
    .refine((v) => v === '' || /^https?:\/\/\S+\.\S+/.test(v), 'Adresse web invalide (commence par https://).'),
})
type Values = z.infer<typeof schema>
const FIELDS = Object.keys(schema.shape)

export function GeneralStep({ profile, onSaved }: { profile: ProfessionalProfile; onSaved: () => void }) {
  const save = useProfileMutation(professionalApi.update)
  const uploadPhoto = useProfileMutation(({ kind, file }: { kind: 'profile' | 'cover'; file: File }) =>
    professionalApi.uploadPhoto(kind, file, file.name),
  )
  const removePhoto = useProfileMutation(professionalApi.removePhoto)
  const [formError, setFormError] = useState<string | null>(null)

  const { register, handleSubmit, setError, formState } = useZodForm<Values>(schema, {
    defaultValues: {
      professional_title: profile.professional_title,
      short_description: profile.short_description,
      biography: profile.biography,
      years_of_experience: profile.years_of_experience?.toString() ?? '',
      phone_number_public: profile.phone_number_public,
      whatsapp_number: profile.whatsapp_number ?? '',
      email_public: profile.email_public,
      website: profile.website,
    },
  })
  const errors = formState.errors

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null)
    try {
      await save.mutateAsync({ ...values, years_of_experience: optionalNumber(values.years_of_experience) })
      onSaved()
    } catch (error) {
      setFormError(applyApiErrors(error, setError, {}, FIELDS))
    }
  })

  return (
    <div className="space-y-6">
      <div className="grid gap-6 sm:grid-cols-2">
        <ImageUploadField
          label="Photo de profil"
          shape="round"
          imageUrl={profile.profile_photo_thumbnail_url ?? profile.profile_photo_url}
          onUpload={(file) => uploadPhoto.mutateAsync({ kind: 'profile', file })}
          onRemove={() => removePhoto.mutateAsync('profile')}
        />
        <ImageUploadField
          label="Photo de couverture"
          shape="wide"
          imageUrl={profile.cover_photo_url}
          onUpload={(file) => uploadPhoto.mutateAsync({ kind: 'cover', file })}
          onRemove={() => removePhoto.mutateAsync('cover')}
          hint="Facultative. Une photo de votre atelier ou de votre travail."
        />
      </div>

      <form onSubmit={onSubmit} noValidate className="space-y-5">
        {formError && <FormAlert tone="error">{formError}</FormAlert>}
        <Field label="Intitulé professionnel" error={errors.professional_title?.message} hint="Ex. Couturière — tenues de cérémonie">
          {({ inputId, describedBy, invalid }) => (
            <TextInput {...register('professional_title')} id={inputId} aria-describedby={describedBy} aria-invalid={invalid} />
          )}
        </Field>
        <Field label="Description courte" error={errors.short_description?.message} hint="Une phrase qui résume votre activité.">
          {({ inputId, describedBy, invalid }) => (
            <TextInput {...register('short_description')} id={inputId} aria-describedby={describedBy} aria-invalid={invalid} />
          )}
        </Field>
        <Field label="Présentation détaillée" optional error={errors.biography?.message}>
          {({ inputId, invalid }) => <TextArea {...register('biography')} id={inputId} rows={6} aria-invalid={invalid} />}
        </Field>
        <Field label="Années d’expérience" optional error={errors.years_of_experience?.message}>
          {({ inputId, invalid }) => (
            <TextInput {...register('years_of_experience')} id={inputId} inputMode="numeric" className="max-w-32" aria-invalid={invalid} />
          )}
        </Field>

        <fieldset className="space-y-4 rounded-2xl border border-line p-4">
          <legend className="px-1 text-sm font-semibold">Coordonnées affichées sur votre profil (facultatives)</legend>
          <p className="text-sm text-muted">
            Votre numéro de connexion reste privé. N’indiquez ici que ce que vous souhaitez rendre public.
          </p>
          <Field label="Téléphone public" optional error={errors.phone_number_public?.message}>
            {({ inputId, invalid }) => (
              <TextInput {...register('phone_number_public')} id={inputId} type="tel" placeholder="Ex. 90 12 34 56" aria-invalid={invalid} />
            )}
          </Field>
          <Field
            label="Numéro WhatsApp"
            optional
            hint="Visible par tout le monde sur votre profil : les clients vous écrivent directement."
            error={errors.whatsapp_number?.message}
          >
            {({ inputId, describedBy, invalid }) => (
              <TextInput {...register('whatsapp_number')} id={inputId} type="tel" placeholder="Ex. 90 12 34 56" aria-describedby={describedBy} aria-invalid={invalid} />
            )}
          </Field>
          <Field label="E-mail public" optional error={errors.email_public?.message}>
            {({ inputId, invalid }) => <TextInput {...register('email_public')} id={inputId} type="email" aria-invalid={invalid} />}
          </Field>
          <Field label="Site web" optional error={errors.website?.message}>
            {({ inputId, invalid }) => (
              <TextInput {...register('website')} id={inputId} type="url" placeholder="https://" aria-invalid={invalid} />
            )}
          </Field>
        </fieldset>

        <Button type="submit" size="lg" disabled={formState.isSubmitting}>
          {formState.isSubmitting ? 'Enregistrement…' : 'Enregistrer et continuer'}
        </Button>
      </form>
    </div>
  )
}
