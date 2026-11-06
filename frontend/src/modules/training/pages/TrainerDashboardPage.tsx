import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BookPlus, Users } from 'lucide-react'
import { EmptyState, ErrorState, LoadingState, } from '../../../components/common/EmptyState'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { FormAlert } from '../../../components/ui/Form'
import { paths } from '../../../routes/paths'
import { errorMessage } from '../../../utils/errors'
import { useAuth } from '../../auth/useAuth'
import { trainingApi } from '../api'
import { TrainerGate } from '../components/TrainerGate'
import { TrainingCard } from '../components/TrainingCard'
import { trainingLinks } from '../links'

export function StatsGrid({ stats }: { stats: { label: string; value: number }[] }) {
  return (
    <ul className="grid grid-cols-2 gap-3 md:grid-cols-5">
      {stats.map((stat) => (
        <li key={stat.label} className="rounded-2xl border border-line bg-white p-4">
          <p className="text-2xl font-bold text-primary-900">{stat.value}</p>
          <p className="text-sm text-muted">{stat.label}</p>
        </li>
      ))}
    </ul>
  )
}

function Invitations() {
  const queryClient = useQueryClient()
  const invitations = useQuery({ queryKey: ['training', 'invitations'], queryFn: trainingApi.invitations })
  const respond = useMutation({
    mutationFn: ({ id, accept }: { id: string; accept: boolean }) => trainingApi.respondInvitation(id, accept),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['training'] }),
  })
  const pending = invitations.data?.filter((member) => member.status === 'INVITED') ?? []
  if (pending.length === 0) return null
  return (
    <Card className="space-y-3">
      <h2 className="text-lg font-semibold text-primary-900">Invitations de centres</h2>
      {respond.isError && <FormAlert tone="error">{errorMessage(respond.error)}</FormAlert>}
      {pending.map((member) => (
        <div key={member.id} className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-sm"><strong>{member.organization_name}</strong> vous invite à rejoindre son équipe de formateurs.</p>
          <div className="flex gap-2">
            <Button disabled={respond.isPending} onClick={() => respond.mutate({ id: member.id, accept: true })}>Accepter</Button>
            <Button variant="secondary" disabled={respond.isPending} onClick={() => respond.mutate({ id: member.id, accept: false })}>Refuser</Button>
          </div>
        </div>
      ))}
    </Card>
  )
}

export function TrainerDashboardPage() {
  return (
    <TrainerGate>
      <TrainerDashboard />
    </TrainerGate>
  )
}

function TrainerDashboard() {
  const { user } = useAuth()
  const stats = useQuery({ queryKey: ['training', 'stats'], queryFn: trainingApi.stats })
  const trainings = useQuery({ queryKey: ['training', 'mine'], queryFn: () => trainingApi.mine({ page_size: 50 }) })
  const isCenter = user?.roles.some((role) => role.code === 'TRAINING_CENTER')
  return (
    <>
      <Container className="space-y-6 py-8">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-sm font-medium text-accent-700">Espace formateur</p>
            <h1 className="text-2xl font-bold text-primary-900">Mes formations</h1>
          </div>
          <div className="flex flex-wrap gap-2">
            <ButtonLink to={paths.trainerNewTraining}><BookPlus aria-hidden="true" className="size-4" />Créer une formation</ButtonLink>
            <ButtonLink to={paths.trainerProfile} variant="secondary">Mon profil formateur</ButtonLink>
            {isCenter && <ButtonLink to={paths.centerSpace} variant="secondary">Espace centre</ButtonLink>}
          </div>
        </div>
        <Invitations />
        {stats.data && (
          <StatsGrid
            stats={[
              { label: 'Formations publiées', value: stats.data.published_trainings },
              { label: 'Inscriptions reçues', value: stats.data.applications },
              { label: 'Candidatures en attente', value: stats.data.pending_applications },
              { label: 'Apprenants acceptés', value: stats.data.accepted_learners },
              { label: 'Formations terminées', value: stats.data.completed_trainings },
            ]}
          />
        )}
        {stats.isError && <ErrorState error={stats.error} onRetry={() => stats.refetch()} />}
        {trainings.isPending && <LoadingState label="Chargement de vos formations…" />}
        {trainings.isError && <ErrorState error={trainings.error} onRetry={() => trainings.refetch()} />}
        {trainings.data?.count === 0 && (
          <EmptyState icon={Users} title="Vous n’avez pas encore de formation" action={<ButtonLink to={paths.trainerNewTraining}>Créer ma première formation</ButtonLink>}>
            Décrivez votre formation, publiez-la : les apprenants pourront postuler.
          </EmptyState>
        )}
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {trainings.data?.results.map((training) => (
            <li key={training.id}>
              <TrainingCard
                training={training}
                to={trainingLinks.manage(training.id)}
                showStatus
                footer={
                  <span className="text-sm text-muted">
                    {training.pending_total > 0 ? `${training.pending_total} candidature(s) en attente · ` : ''}
                    {training.accepted_total}/{training.capacity} accepté(s)
                  </span>
                }
              />
            </li>
          ))}
        </ul>
      </Container>
    </>
  )
}
