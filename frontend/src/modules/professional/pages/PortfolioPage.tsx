import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowDown, ArrowUp, ImagePlus, LoaderCircle, Pencil, Plus, Star, Trash2, Video } from 'lucide-react'
import { useState } from 'react'
import { z } from 'zod'
import { IMAGE_ACCEPT } from '../../../components/common/ImageUploadField'
import { Badge } from '../../../components/ui/Badge'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { Checkbox, Field, FormAlert, TextArea, TextInput } from '../../../components/ui/Form'
import { useZodForm } from '../../../hooks/useZodForm'
import { paths } from '../../../routes/paths'
import { ApiError } from '../../../services/api'
import type { PortfolioItem, ProfessionalProfile } from '../../../types/profile'
import { compressImage } from '../../../utils/compressImage'
import { formatMonthYear } from '../../../utils/format'
import { applyApiErrors } from '../../auth/formErrors'
import { MY_PROFILE_KEY, professionalApi } from '../api'
import { ProfessionalGate } from '../components/ProfessionalGate'

const PORTFOLIO_KEY = ['professional', 'portfolio']

const itemSchema = z.object({
  title: z.string().trim().min(3, 'Le titre doit comporter au moins 3 caractères.').max(120),
  description: z.string().trim().max(2000, '2 000 caractères maximum.'),
  completion_date: z.string(),
  location_text: z.string().trim().max(120),
  is_featured: z.boolean(),
  is_private: z.boolean(),
})
type ItemValues = z.infer<typeof itemSchema>

function usePortfolio() {
  const queryClient = useQueryClient()
  const refresh = () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: PORTFOLIO_KEY }),
      queryClient.invalidateQueries({ queryKey: MY_PROFILE_KEY }),
    ])
  return { query: useQuery({ queryKey: PORTFOLIO_KEY, queryFn: professionalApi.portfolio.list }), refresh }
}

function ItemForm({
  initial,
  professionId,
  onDone,
}: {
  initial?: PortfolioItem
  professionId: number | null
  onDone: (item?: PortfolioItem) => void
}) {
  const { refresh } = usePortfolio()
  const [error, setError] = useState<string | null>(null)
  const { register, handleSubmit, setError: setFieldError, formState } = useZodForm<ItemValues>(itemSchema, {
    defaultValues: {
      title: initial?.title ?? '',
      description: initial?.description ?? '',
      completion_date: initial?.completion_date ?? '',
      location_text: initial?.location_label ?? '',
      is_featured: initial?.is_featured ?? false,
      is_private: initial?.visibility_status === 'PRIVATE',
    },
  })

  const onSubmit = handleSubmit(async ({ is_private, completion_date, ...values }) => {
    setError(null)
    const payload = {
      ...values,
      completion_date: completion_date || null,
      visibility_status: is_private ? 'PRIVATE' : 'PUBLIC',
      ...(initial ? {} : { profession: professionId }),
    }
    try {
      const item = initial
        ? await professionalApi.portfolio.update(initial.id, payload)
        : await professionalApi.portfolio.create(payload)
      await refresh()
      onDone(item)
    } catch (exc) {
      setError(applyApiErrors(exc, setFieldError, {}, ['title', 'description', 'location_text']))
    }
  })

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-4" aria-label={initial ? 'Modifier la réalisation' : 'Nouvelle réalisation'}>
      {error && <FormAlert tone="error">{error}</FormAlert>}
      <Field label="Titre" error={formState.errors.title?.message}>
        {({ inputId, invalid }) => <TextInput {...register('title')} id={inputId} aria-invalid={invalid} />}
      </Field>
      <Field label="Description" optional error={formState.errors.description?.message}>
        {({ inputId }) => <TextArea {...register('description')} id={inputId} rows={3} />}
      </Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Date de réalisation" optional>
          {({ inputId }) => <TextInput {...register('completion_date')} id={inputId} type="date" />}
        </Field>
        <Field label="Lieu" optional>
          {({ inputId }) => <TextInput {...register('location_text')} id={inputId} placeholder="Ex. Kpalimé" />}
        </Field>
      </div>
      <div>
        <Checkbox {...register('is_featured')} label="Mettre en avant cette réalisation" />
        <Checkbox {...register('is_private')} label="Réalisation privée (non visible sur ma page publique)" />
      </div>
      <div className="flex gap-2">
        <Button type="submit" disabled={formState.isSubmitting}>
          {formState.isSubmitting ? 'Enregistrement…' : initial ? 'Enregistrer' : 'Créer la réalisation'}
        </Button>
        <Button variant="ghost" onClick={() => onDone()}>
          Annuler
        </Button>
      </div>
    </form>
  )
}

function MediaManager({ item }: { item: PortfolioItem }) {
  const { refresh } = usePortfolio()
  const [error, setError] = useState<string | null>(null)
  const upload = useMutation({
    mutationFn: async (files: File[]) => {
      for (const file of files) {
        const prepared = file.type.startsWith('image/') ? await compressImage(file) : file
        await professionalApi.portfolio.uploadMedia(item.id, prepared)
      }
    },
    onSuccess: () => setError(null),
    onError: (exc) => setError(exc instanceof ApiError ? (exc.fields?.file?.join(' ') ?? exc.message) : 'Envoi impossible.'),
    onSettled: () => void refresh(),
  })
  const action = useMutation({
    mutationFn: (run: () => Promise<unknown>) => run(),
    onSettled: () => void refresh(),
  })

  return (
    <div className="space-y-3">
      <ul className="grid grid-cols-3 gap-2 sm:grid-cols-5" aria-label={`Médias de ${item.title}`}>
        {item.media.map((media) => (
          <li key={media.id} className="relative overflow-hidden rounded-xl border border-line">
            {media.media_type === 'IMAGE' ? (
              <img src={media.thumbnail_url ?? media.url} alt="" className="aspect-square w-full object-cover" loading="lazy" />
            ) : (
              <div className="flex aspect-square items-center justify-center bg-ink text-white">
                <Video aria-hidden="true" className="size-6" />
                <span className="sr-only">Vidéo</span>
              </div>
            )}
            {item.cover_id === media.id && (
              <span className="absolute top-1 left-1 rounded-full bg-primary-700 px-2 py-0.5 text-[10px] font-semibold text-white">
                Principale
              </span>
            )}
            <div className="flex justify-between bg-white/95 p-1">
              {media.media_type === 'IMAGE' && item.cover_id !== media.id ? (
                <button
                  type="button"
                  className="rounded px-1 text-xs text-primary-700 underline"
                  onClick={() => action.mutate(() => professionalApi.portfolio.setCover(item.id, media.id))}
                >
                  Principale
                </button>
              ) : (
                <span />
              )}
              <button
                type="button"
                aria-label="Supprimer ce média"
                className="rounded p-1 text-danger"
                onClick={() => {
                  if (window.confirm('Supprimer ce média ?')) action.mutate(() => professionalApi.portfolio.removeMedia(item.id, media.id))
                }}
              >
                <Trash2 aria-hidden="true" className="size-3.5" />
              </button>
            </div>
          </li>
        ))}
      </ul>
      <label className="inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-xl border border-line bg-white px-4 text-sm font-semibold hover:bg-sand-100">
        {upload.isPending ? <LoaderCircle aria-hidden="true" className="size-4 animate-spin" /> : <ImagePlus aria-hidden="true" className="size-4" />}
        {upload.isPending ? 'Envoi en cours…' : 'Ajouter des photos ou une vidéo'}
        <input
          type="file"
          multiple
          accept={`${IMAGE_ACCEPT},video/mp4`}
          className="sr-only"
          aria-label={`Ajouter des médias à ${item.title}`}
          disabled={upload.isPending}
          onChange={(event) => {
            const files = Array.from(event.target.files ?? [])
            event.target.value = ''
            if (files.length) upload.mutate(files)
          }}
        />
      </label>
      <p className="text-xs text-muted">Photos JPG, PNG ou WebP (allégées avant l’envoi) ; une vidéo MP4 par réalisation.</p>
      {error && (
        <p role="alert" className="text-sm text-danger">
          {error}
        </p>
      )}
    </div>
  )
}

function Portfolio({ profile }: { profile: ProfessionalProfile }) {
  const { query, refresh } = usePortfolio()
  const [editing, setEditing] = useState<string | null>(null)
  const reorder = useMutation({ mutationFn: professionalApi.portfolio.reorder, onSettled: () => void refresh() })
  const remove = useMutation({ mutationFn: professionalApi.portfolio.remove, onSettled: () => void refresh() })
  const items = query.data ?? []

  const move = (index: number, delta: number) => {
    const ids = items.map((item) => item.id)
    const [moved] = ids.splice(index, 1)
    ids.splice(index + delta, 0, moved)
    reorder.mutate(ids)
  }

  return (
    <Container className="max-w-4xl space-y-6 py-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-sm font-medium text-accent-700">Espace professionnel</p>
          <h1 className="text-2xl font-bold text-primary-900">Mon portfolio</h1>
        </div>
        <div className="flex gap-2">
          <ButtonLink to={paths.professionalSpace} variant="ghost">
            Retour
          </ButtonLink>
          {editing !== 'new' && (
            <Button onClick={() => setEditing('new')}>
              <Plus aria-hidden="true" className="size-4" />
              Ajouter une réalisation
            </Button>
          )}
        </div>
      </div>
      <p className="text-muted">
        Présentez vos travaux. Les photos ne sont pas obligatoires : une description suffit si vous n’avez pas d’image.
      </p>

      {editing === 'new' && (
        <Card>
          <ItemForm professionId={profile.main_profession?.id ?? null} onDone={(item) => setEditing(item ? `media-${item.id}` : null)} />
        </Card>
      )}

      {query.isPending && <p className="text-muted">Chargement…</p>}
      {query.isError && <FormAlert tone="error">Impossible de charger votre portfolio.</FormAlert>}
      {query.data && items.length === 0 && editing !== 'new' && (
        <Card className="text-center text-muted">Aucune réalisation pour le moment.</Card>
      )}

      <ul className="space-y-4">
        {items.map((item, index) => (
          <li key={item.id}>
            <Card className="space-y-4">
              {editing === `edit-${item.id}` ? (
                <ItemForm initial={item} professionId={null} onDone={() => setEditing(null)} />
              ) : (
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <h2 className="flex items-center gap-2 text-lg font-semibold">
                      {item.is_featured && <Star aria-label="Mise en avant" className="size-4 fill-accent-400 text-accent-500" />}
                      {item.title}
                    </h2>
                    <p className="text-sm text-muted">
                      {[item.profession?.name, item.location_label, formatMonthYear(item.completion_date)].filter(Boolean).join(' · ')}
                    </p>
                    <div className="mt-1 flex gap-2">
                      <Badge tone={item.visibility_status === 'PUBLIC' ? 'success' : 'neutral'}>
                        {item.visibility_status === 'PUBLIC' ? 'Publique' : 'Privée'}
                      </Badge>
                      <Badge>{item.media.length} média(s)</Badge>
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-1">
                    <Button variant="ghost" className="min-h-9 px-2" aria-label={`Monter ${item.title}`} disabled={index === 0 || reorder.isPending} onClick={() => move(index, -1)}>
                      <ArrowUp aria-hidden="true" className="size-4" />
                    </Button>
                    <Button
                      variant="ghost"
                      className="min-h-9 px-2"
                      aria-label={`Descendre ${item.title}`}
                      disabled={index === items.length - 1 || reorder.isPending}
                      onClick={() => move(index, 1)}
                    >
                      <ArrowDown aria-hidden="true" className="size-4" />
                    </Button>
                    <Button variant="ghost" className="min-h-9 px-2" aria-label={`Modifier ${item.title}`} onClick={() => setEditing(`edit-${item.id}`)}>
                      <Pencil aria-hidden="true" className="size-4" />
                    </Button>
                    <Button
                      variant="ghost"
                      className="min-h-9 px-2"
                      aria-label={`Supprimer ${item.title}`}
                      disabled={remove.isPending}
                      onClick={() => {
                        if (window.confirm(`Supprimer « ${item.title} » et ses médias ? Cette action est définitive.`)) remove.mutate(item.id)
                      }}
                    >
                      <Trash2 aria-hidden="true" className="size-4" />
                    </Button>
                  </div>
                </div>
              )}
              {item.description && editing !== `edit-${item.id}` && <p className="text-sm">{item.description}</p>}
              <MediaManager item={item} />
            </Card>
          </li>
        ))}
      </ul>
    </Container>
  )
}

export function PortfolioPage() {
  return <ProfessionalGate>{(profile) => <Portfolio profile={profile} />}</ProfessionalGate>
}
