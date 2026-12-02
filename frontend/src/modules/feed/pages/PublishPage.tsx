import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Camera, X } from 'lucide-react'
import { useEffect, useMemo, useRef, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Container } from '../../../components/ui/Container'
import { Field, FormAlert, TextArea, TextInput } from '../../../components/ui/Form'
import { ApiError } from '../../../services/api'
import { paths } from '../../../routes/paths'
import { compressImage } from '../../../utils/compressImage'
import { errorMessage } from '../../../utils/errors'
import { useAuth } from '../../auth/useAuth'
import { feedApi } from '../api'
import { checkSelection, isVideo, MAX_PHOTOS, MAX_VIDEO_SECONDS } from '../mediaChecks'

function Preview({ file, onRemove }: { file: File; onRemove: () => void }) {
  const url = useMemo(() => URL.createObjectURL(file), [file])
  useEffect(() => () => URL.revokeObjectURL(url), [url])
  return (
    <li className="relative size-28 overflow-hidden rounded-2xl bg-ink">
      {isVideo(file) ? (
        <video src={url} muted playsInline preload="metadata" className="size-full object-cover" aria-label="Aperçu de la vidéo" />
      ) : (
        <img src={url} alt="Aperçu de la photo" className="size-full object-cover" />
      )}
      <button
        type="button"
        onClick={onRemove}
        aria-label={`Retirer ${file.name}`}
        className="absolute top-1 right-1 flex size-9 items-center justify-center rounded-full bg-white text-ink shadow"
      >
        <X aria-hidden="true" className="size-5" />
      </button>
    </li>
  )
}

/** Publier une réalisation : une photo, plusieurs photos ou une courte vidéo, et quelques mots. */
export function PublishPage() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const input = useRef<HTMLInputElement>(null)
  const [files, setFiles] = useState<File[]>([])
  const [caption, setCaption] = useState('')
  const [place, setPlace] = useState('')
  const [problem, setProblem] = useState<string | null>(null)

  const isProfessional = Boolean(user?.roles.some((role) => role.code === 'PROFESSIONAL'))

  const publish = useMutation({
    mutationFn: async () => {
      const form = new FormData()
      form.append('caption', caption.trim())
      if (place.trim()) form.append('location_text', place.trim())
      for (const file of files) form.append('files', isVideo(file) ? file : await compressImage(file))
      return feedApi.create(form)
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['feed'] })
      navigate(paths.myPosts)
    },
  })

  const choose = async (picked: File[]) => {
    const next = [...files.filter((file) => !isVideo(file) && !picked.some(isVideo)), ...picked]
    const message = await checkSelection(next)
    setProblem(message)
    if (!message) setFiles(next)
  }

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (files.length === 0) return setProblem('Choisissez une photo ou une vidéo.')
    if (caption.trim().length < 3) return setProblem('Écrivez quelques mots pour décrire votre travail.')
    setProblem(null)
    publish.mutate()
  }

  if (!isProfessional) {
    return (
      <Container className="max-w-xl space-y-4 py-10">
        <h1 className="text-3xl font-bold text-primary-900">Publier une réalisation</h1>
        <FormAlert tone="info">
          Seuls les artisans et les professionnels peuvent publier. Si c’est votre métier, ajoutez le rôle « Professionnel » à votre compte.
        </FormAlert>
        <ButtonLink to={paths.dashboard} size="lg">
          Aller dans mon espace
        </ButtonLink>
      </Container>
    )
  }

  const code = publish.error instanceof ApiError ? publish.error.code : ''
  return (
    <Container className="max-w-xl py-8">
      <h1 className="text-3xl font-bold text-primary-900">Publier une réalisation</h1>
      <p className="mt-1 text-lg text-muted">Montrez votre travail : il apparaîtra dans le fil, vu par tous les clients.</p>

      <form onSubmit={submit} className="mt-6 space-y-6" noValidate>
        <section aria-labelledby="media-title" className="space-y-3">
          <h2 id="media-title" className="text-xl font-bold text-primary-900">
            1. Photo ou vidéo
          </h2>
          <input
            ref={input}
            type="file"
            accept="image/jpeg,image/png,image/webp,video/mp4"
            multiple
            className="sr-only"
            aria-label="Choisir des photos ou une vidéo"
            onChange={(event) => {
              const picked = Array.from(event.target.files ?? [])
              event.target.value = ''
              void choose(picked)
            }}
          />
          <Button type="button" size="lg" variant="secondary" className="w-full" onClick={() => input.current?.click()}>
            <Camera aria-hidden="true" className="size-6" />
            {files.length === 0 ? 'Choisir une photo ou une vidéo' : 'Ajouter ou changer'}
          </Button>
          <p className="text-base text-muted">
            Une vidéo de {MAX_VIDEO_SECONDS} secondes au plus (format MP4), ou jusqu’à {MAX_PHOTOS} photos.
          </p>
          {files.length > 0 && (
            <ul className="flex flex-wrap gap-3">
              {files.map((file) => (
                <Preview key={`${file.name}-${file.size}-${file.lastModified}`} file={file} onRemove={() => setFiles(files.filter((item) => item !== file))} />
              ))}
            </ul>
          )}
        </section>

        <section aria-labelledby="text-title" className="space-y-4">
          <h2 id="text-title" className="text-xl font-bold text-primary-900">
            2. Quelques mots
          </h2>
          <Field label="Décrivez votre travail" hint="Exemple : Robe de mariée en wax, cousue main en 3 semaines.">
            {({ inputId }) => <TextArea id={inputId} rows={4} maxLength={2000} value={caption} onChange={(e) => setCaption(e.target.value)} />}
          </Field>
          <Field label="Où ?" optional hint="Exemple : Lomé, quartier Bè">
            {({ inputId }) => <TextInput id={inputId} maxLength={120} value={place} onChange={(e) => setPlace(e.target.value)} />}
          </Field>
        </section>

        {problem && <FormAlert tone="error">{problem}</FormAlert>}
        {publish.isError && (
          <FormAlert tone="error">
            {errorMessage(publish.error)}
            {code === 'profile_not_published' && (
              <>
                {' '}
                <a className="font-semibold underline" href={paths.professionalProfile}>
                  Publier mon profil
                </a>
              </>
            )}
          </FormAlert>
        )}
        <Button type="submit" size="lg" className="w-full" disabled={publish.isPending}>
          {publish.isPending ? 'Envoi en cours…' : 'Publier'}
        </Button>
      </form>
    </Container>
  )
}
