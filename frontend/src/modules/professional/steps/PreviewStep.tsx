import { useQuery } from '@tanstack/react-query'
import { CircleCheck, CircleDashed, ExternalLink } from 'lucide-react'
import { Badge } from '../../../components/ui/Badge'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { FormAlert } from '../../../components/ui/Form'
import { ApiError } from '../../../services/api'
import type { ProfessionalProfile } from '../../../types/profile'
import { professionalApi } from '../api'
import { ProfileView } from '../components/ProfileView'
import { useProfileMutation } from '../useSaveProfile'

export function PreviewStep({ profile }: { profile: ProfessionalProfile }) {
  const preview = useQuery({ queryKey: ['professional', 'preview'], queryFn: professionalApi.preview })
  const publish = useProfileMutation(professionalApi.publish)
  const unpublish = useProfileMutation(professionalApi.unpublish)
  const { publication } = profile
  const missing = publication.requirements.filter((item) => !item.done)
  const error = publish.error ?? unpublish.error

  return (
    <div className="space-y-6">
      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="text-lg font-semibold">Publication</h3>
          <Badge tone={publication.status === 'PUBLISHED' ? 'success' : publication.status === 'SUSPENDED' ? 'danger' : 'neutral'}>
            {publication.status_label}
          </Badge>
        </div>
        {publication.status === 'SUSPENDED' && (
          <FormAlert tone="error">
            Votre profil a été suspendu par l’administration{publication.suspension_reason ? ` : ${publication.suspension_reason}` : ''}.
          </FormAlert>
        )}
        <ul className="space-y-1" aria-label="Conditions de publication">
          {publication.requirements.map((item) => (
            <li key={item.key} className="flex items-center gap-2 text-sm">
              {item.done ? (
                <CircleCheck aria-hidden="true" className="size-4 text-success" />
              ) : (
                <CircleDashed aria-hidden="true" className="size-4 text-muted" />
              )}
              <span className={item.done ? '' : 'text-muted'}>
                {item.label}
                <span className="sr-only">{item.done ? ' : fait' : ' : à faire'}</span>
              </span>
            </li>
          ))}
        </ul>
        {error && <FormAlert tone="error">{error instanceof ApiError ? (error.fields?.non_field_errors?.join(' ') ?? error.message) : 'Opération impossible.'}</FormAlert>}
        <div className="flex flex-wrap gap-2">
          {publication.status === 'PUBLISHED' ? (
            <>
              <ButtonLink to={`/professionnels/${profile.slug}`} variant="secondary">
                <ExternalLink aria-hidden="true" className="size-4" />
                Voir ma page publique
              </ButtonLink>
              <Button variant="ghost" disabled={unpublish.isPending} onClick={() => unpublish.mutate()}>
                Retirer de la publication
              </Button>
            </>
          ) : (
            publication.status !== 'SUSPENDED' && (
              <Button size="lg" disabled={missing.length > 0 || publish.isPending} onClick={() => publish.mutate()}>
                {publish.isPending ? 'Publication…' : 'Publier mon profil'}
              </Button>
            )
          )}
        </div>
        {missing.length > 0 && publication.status === 'DRAFT' && (
          <p className="text-sm text-muted">Complétez les éléments ci-dessus pour pouvoir publier.</p>
        )}
      </Card>

      <section aria-labelledby="preview-title" className="space-y-3">
        <h3 id="preview-title" className="font-semibold">
          Aperçu : ce que verront les visiteurs
        </h3>
        {preview.isPending && <p className="text-sm text-muted">Chargement de l’aperçu…</p>}
        {preview.isError && <FormAlert tone="error">Aperçu indisponible.</FormAlert>}
        {preview.data && (
          <div className="rounded-3xl border-2 border-dashed border-line p-2 sm:p-4">
            <ProfileView profile={preview.data} />
          </div>
        )}
      </section>
    </div>
  )
}
