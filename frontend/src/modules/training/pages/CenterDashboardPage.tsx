import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Building2, UserPlus } from 'lucide-react'
import { useState } from 'react'
import { EmptyState, ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Badge } from '../../../components/ui/Badge'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { Field, FormAlert, TextInput } from '../../../components/ui/Form'
import { paths } from '../../../routes/paths'
import { ApiError } from '../../../services/api'
import { errorMessage } from '../../../utils/errors'
import { useAuth } from '../../auth/useAuth'
import { trainingApi } from '../api'
import { TrainingCard } from '../components/TrainingCard'
import { trainingLinks } from '../links'
import { StatsGrid } from './TrainerDashboardPage'

function CenterGate({ children }: { children: React.ReactNode }) {
  const { user } = useAuth()
  if (user?.roles.some((role) => role.code === 'TRAINING_CENTER')) return <>{children}</>
  return (
    <Container className="max-w-xl space-y-4 py-16 text-center">
      <Building2 aria-hidden="true" className="mx-auto size-12 text-primary-700" />
      <h1 className="text-2xl font-bold text-primary-900">Espace centre de formation</h1>
      <p className="text-muted">Le rôle « Centre de formation » est validé par l’administration. Faites la demande depuis votre espace personnel.</p>
      <div className="flex justify-center"><ButtonLink to={paths.dashboard}>Aller à mon espace</ButtonLink></div>
    </Container>
  )
}

export function CenterDashboardPage() {
  return (
    <CenterGate>
      <CenterDashboard />
    </CenterGate>
  )
}

function CenterDashboard() {
  const queryClient = useQueryClient()
  const [phone, setPhone] = useState('')
  const center = useQuery({ queryKey: ['training', 'center-me'], queryFn: trainingApi.myCenter, retry: false })
  const trainings = useQuery({ queryKey: ['training', 'mine', 'center'], queryFn: () => trainingApi.mine({ page_size: 50 }) })
  const invite = useMutation({
    mutationFn: () => trainingApi.inviteTrainer(phone),
    onSuccess: async () => {
      setPhone('')
      await queryClient.invalidateQueries({ queryKey: ['training', 'center-me'] })
    },
  })
  const remove = useMutation({ mutationFn: trainingApi.removeTrainer, onSuccess: () => queryClient.invalidateQueries({ queryKey: ['training'] }) })
  const noCenter = center.error instanceof ApiError && center.error.status === 404
  const members = center.data?.members.filter((member) => member.status === 'ACTIVE' || member.status === 'INVITED') ?? []

  return (
    <>
      <Container className="space-y-6 py-8">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-sm font-medium text-accent-700">Espace centre de formation</p>
            <h1 className="text-2xl font-bold text-primary-900">{center.data?.center.organization_name ?? 'Mon centre'}</h1>
          </div>
          <div className="flex flex-wrap gap-2">
            <ButtonLink to={paths.trainerNewTraining}>Créer un programme</ButtonLink>
            <ButtonLink to={paths.organization} variant="secondary">Profil du centre</ButtonLink>
            {center.data && <ButtonLink to={trainingLinks.center(center.data.center.slug)} variant="secondary">Page publique</ButtonLink>}
          </div>
        </div>

        {center.isPending && <LoadingState />}
        {noCenter && (
          <EmptyState icon={Building2} title="Créez d’abord le profil de votre centre" action={<ButtonLink to={paths.organization}>Créer le profil du centre</ButtonLink>}>
            Choisissez le type « Centre de formation » : il sera présenté publiquement avec ses programmes.
          </EmptyState>
        )}
        {center.isError && !noCenter && <ErrorState error={center.error} onRetry={() => center.refetch()} />}

        {center.data && (
          <>
            <StatsGrid
              stats={[
                { label: 'Programmes publiés', value: center.data.stats.published_trainings },
                { label: 'Inscriptions reçues', value: center.data.stats.applications },
                { label: 'Candidatures en attente', value: center.data.stats.pending_applications },
                { label: 'Apprenants acceptés', value: center.data.stats.accepted_learners },
                { label: 'Formateurs actifs', value: center.data.stats.trainers ?? 0 },
              ]}
            />

            <section aria-labelledby="programs" className="space-y-3">
              <h2 id="programs" className="text-lg font-semibold text-primary-900">Programmes</h2>
              {trainings.isPending && <LoadingState />}
              {trainings.data?.count === 0 && <p className="text-sm text-muted">Aucun programme. Créez une formation en cochant « Publier au nom de mon centre ».</p>}
              <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {trainings.data?.results.map((training) => (
                  <li key={training.id}>
                    <TrainingCard training={training} to={trainingLinks.manage(training.id)} showStatus footer={<span className="text-sm text-muted">{training.accepted_total}/{training.capacity} accepté(s){training.pending_total ? ` · ${training.pending_total} en attente` : ''}</span>} />
                  </li>
                ))}
              </ul>
            </section>

            <section aria-labelledby="trainers" className="space-y-3">
              <h2 id="trainers" className="text-lg font-semibold text-primary-900">Formateurs du centre</h2>
              <Card className="space-y-3">
                <form
                  className="flex flex-wrap items-end gap-2"
                  onSubmit={(event) => {
                    event.preventDefault()
                    if (phone.trim()) invite.mutate()
                  }}
                >
                  <div className="min-w-56 flex-1">
                    <Field label="Inviter un formateur par son numéro" hint="Il doit avoir activé le rôle Formateur ; il devra accepter l’invitation.">
                      {({ inputId }) => <TextInput id={inputId} type="tel" inputMode="tel" value={phone} placeholder="90 12 34 56" onChange={(e) => setPhone(e.target.value)} />}
                    </Field>
                  </div>
                  <Button type="submit" disabled={invite.isPending || !phone.trim()}><UserPlus aria-hidden="true" className="size-4" />Inviter</Button>
                </form>
                {invite.isSuccess && <FormAlert tone="info">{invite.data.detail}</FormAlert>}
                {(invite.isError || remove.isError) && <FormAlert tone="error">{errorMessage(invite.error ?? remove.error)}</FormAlert>}
                {members.length === 0 && <p className="text-sm text-muted">Aucun formateur rattaché pour l’instant.</p>}
                <ul className="divide-y divide-line">
                  {members.map((member) => (
                    <li key={member.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                      <span className="text-sm font-medium">{member.name}</span>
                      <span className="flex items-center gap-2">
                        <Badge tone={member.status === 'ACTIVE' ? 'success' : 'warning'}>{member.status_label}</Badge>
                        <Button variant="ghost" disabled={remove.isPending} onClick={() => remove.mutate(member.id)}>Retirer</Button>
                      </span>
                    </li>
                  ))}
                </ul>
              </Card>
            </section>
          </>
        )}
      </Container>
    </>
  )
}
