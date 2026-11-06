import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useNavigate, useParams } from 'react-router'
import { ConfirmDialog } from '../../../components/common/ConfirmDialog'
import { ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { Field, FormAlert, TextArea } from '../../../components/ui/Form'
import { paths } from '../../../routes/paths'
import type { ManagedTraining } from '../../../types/training'
import { errorMessage } from '../../../utils/errors'
import { formatDate } from '../../../utils/format'
import { cn } from '../../../utils/cn'
import { trainingApi, useManagedTraining } from '../api'
import { ApplicationsTab, LearnersTab, ModulesTab, SessionsTab } from '../components/ManageTabs'
import { TrainerGate } from '../components/TrainerGate'
import { TrainingStatusBadge } from '../components/TrainingCard'
import { trainingLinks } from '../links'

type Tab = 'applications' | 'learners' | 'modules' | 'sessions'
const TABS: { id: Tab; label: string }[] = [
  { id: 'applications', label: 'Candidatures' },
  { id: 'learners', label: 'Apprenants et suivi' },
  { id: 'modules', label: 'Modules' },
  { id: 'sessions', label: 'Séances et présences' },
]

const ACTION_TEXT: Record<string, { label: string; confirm?: string }> = {
  publish: { label: 'Publier' },
  suspend: { label: 'Suspendre', confirm: 'La formation sera retirée du catalogue (retour en brouillon). Les apprenants déjà acceptés gardent leur place.' },
  start: { label: 'Démarrer la formation', confirm: 'Les inscriptions seront closes et les candidatures non acceptées seront clôturées. Les apprenants acceptés seront prévenus.' },
  complete: { label: 'Marquer comme terminée', confirm: 'Les apprenants acceptés seront prévenus. Vous pourrez encore valider les compétences et délivrer les attestations.' },
  archive: { label: 'Archiver', confirm: 'La formation sera archivée.' },
  cancel: { label: 'Annuler la formation', confirm: 'Tous les candidats seront prévenus. Cette action est définitive.' },
  delete: { label: 'Supprimer le brouillon', confirm: 'Le brouillon sera supprimé définitivement.' },
}
const ORDER = ['publish', 'start', 'complete', 'suspend', 'archive', 'cancel', 'delete']

export function TrainingManagePage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const training = useManagedTraining(id)
  const [tab, setTab] = useState<Tab>('applications')
  const [confirm, setConfirm] = useState<string | null>(null)
  const [reason, setReason] = useState('')
  const [notice, setNotice] = useState<string | null>(null)

  const act = useMutation({
    mutationFn: async (action: string) => {
      if (action === 'delete') return trainingApi.remove(id as string)
      return trainingApi.action(id as string, action as 'publish', action === 'cancel' ? { reason } : {})
    },
    onSuccess: async (_data, action) => {
      setConfirm(null)
      setReason('')
      await queryClient.invalidateQueries({ queryKey: ['training'] })
      if (action === 'delete') navigate(paths.trainerSpace)
      else setNotice(action === 'publish' ? 'Formation publiée (ou envoyée pour validation si votre plateforme l’exige).' : 'Action effectuée.')
    },
  })

  if (training.isPending) return <TrainerGate><LoadingState label="Chargement de la formation…" /></TrainerGate>
  if (training.isError) {
    return (
      <TrainerGate>
        <Container className="max-w-3xl space-y-4 py-8">
          <ErrorState error={training.error} onRetry={() => training.refetch()} />
          <ButtonLink to={paths.trainerSpace} variant="secondary">Retour à mes formations</ButtonLink>
        </Container>
      </TrainerGate>
    )
  }
  const t: ManagedTraining = training.data
  const actions = ORDER.filter((name) => t.allowed_actions.includes(name))
  const errors = Object.values(t.publication_errors).flat()

  return (
    <TrainerGate>
      <Container className="max-w-4xl space-y-6 py-8">
        <div>
          <ButtonLink to={paths.trainerSpace} variant="ghost" className="-ml-3">← Mes formations</ButtonLink>
          <h1 className="text-2xl font-bold text-primary-900">{t.title}</h1>
          <p className="mt-1 flex flex-wrap items-center gap-2 text-sm text-muted">
            <TrainingStatusBadge status={t.status} />
            {formatDate(t.start_date)} → {formatDate(t.end_date)} · {t.accepted_total}/{t.capacity} accepté(s)
            {t.pending_total > 0 && ` · ${t.pending_total} en attente`}
          </p>
        </div>

        {notice && <FormAlert tone="success">{notice}</FormAlert>}
        {act.isError && <FormAlert tone="error">{errorMessage(act.error)}</FormAlert>}
        {t.status === 'PENDING_REVIEW' && <FormAlert tone="info">En attente de validation par l’équipe Artimets : elle apparaîtra au catalogue après approbation.</FormAlert>}
        {t.status_note && <FormAlert tone="info">Note : {t.status_note}</FormAlert>}
        {t.open_reports > 0 && <FormAlert tone="error">{t.open_reports} signalement(s) en cours d’examen par l’administration.</FormAlert>}
        {errors.length > 0 && (
          <FormAlert tone="info">
            Pour publier, complétez :
            <ul className="mt-1 list-disc pl-5">{errors.map((error) => <li key={error}>{error}</li>)}</ul>
          </FormAlert>
        )}

        <Card className="flex flex-wrap gap-2">
          {t.allowed_actions.includes('edit') && <ButtonLink to={trainingLinks.edit(t.id)} variant="secondary">Modifier</ButtonLink>}
          {['PUBLISHED', 'FULL', 'IN_PROGRESS', 'COMPLETED'].includes(t.status) && <ButtonLink to={trainingLinks.detail(t.id)} variant="secondary">Voir l’annonce publique</ButtonLink>}
          {actions.map((name) => (
            <Button key={name} variant={name === 'publish' || name === 'start' ? 'primary' : 'secondary'} disabled={act.isPending} onClick={() => (ACTION_TEXT[name].confirm ? setConfirm(name) : act.mutate(name))}>
              {ACTION_TEXT[name].label}
            </Button>
          ))}
        </Card>

        <div role="tablist" aria-label="Gestion de la formation" className="flex gap-1 overflow-x-auto border-b border-line">
          {TABS.map((item) => (
            <button
              key={item.id}
              type="button"
              role="tab"
              id={`tab-${item.id}`}
              aria-selected={tab === item.id}
              aria-controls={`panel-${item.id}`}
              onClick={() => setTab(item.id)}
              className={cn('min-h-11 shrink-0 border-b-2 px-4 text-sm font-medium', tab === item.id ? 'border-primary-700 text-primary-800' : 'border-transparent text-muted hover:text-ink')}
            >
              {item.label}
            </button>
          ))}
        </div>
        <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`}>
          {tab === 'applications' && <ApplicationsTab training={t} />}
          {tab === 'learners' && <LearnersTab training={t} />}
          {tab === 'modules' && <ModulesTab training={t} />}
          {tab === 'sessions' && <SessionsTab training={t} />}
        </div>

        <ConfirmDialog
          open={confirm !== null}
          title={confirm ? ACTION_TEXT[confirm].label + ' ?' : ''}
          confirmLabel={confirm ? ACTION_TEXT[confirm].label : ''}
          danger={confirm === 'cancel' || confirm === 'delete'}
          busy={act.isPending}
          onCancel={() => setConfirm(null)}
          onConfirm={() => confirm && act.mutate(confirm)}
        >
          <p>{confirm ? ACTION_TEXT[confirm].confirm : ''}</p>
          {confirm === 'cancel' && (
            <Field label="Motif (communiqué aux candidats)" optional>
              {({ inputId }) => <TextArea id={inputId} rows={2} maxLength={255} value={reason} onChange={(e) => setReason(e.target.value)} />}
            </Field>
          )}
        </ConfirmDialog>
      </Container>
    </TrainerGate>
  )
}
