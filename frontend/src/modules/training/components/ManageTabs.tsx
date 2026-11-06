import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowDown, ArrowUp, ClipboardCheck, Users } from 'lucide-react'
import { useState } from 'react'
import { ConfirmDialog } from '../../../components/common/ConfirmDialog'
import { EmptyState, ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Badge } from '../../../components/ui/Badge'
import { Button } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Checkbox, Field, FormAlert, SelectInput, TextArea, TextInput } from '../../../components/ui/Form'
import { ProgressBar } from '../../../components/ui/ProgressBar'
import type { ManagedTraining, ManagerApplication, TrainingModule } from '../../../types/training'
import { errorMessage } from '../../../utils/errors'
import { formatDate } from '../../../utils/format'
import { trainingApi } from '../api'
import { ATTENDANCE, LEVELS } from '../labels'
import { ApplicationStatusBadge } from './TrainingCard'

const ACTION_LABELS: Record<string, string> = {
  review: "Mettre en cours d'examen",
  accept: 'Accepter',
  waitlist: "Liste d'attente",
  reject: 'Refuser',
}
const DECISIONS = ['review', 'accept', 'waitlist', 'reject']

function useRefresh() {
  const queryClient = useQueryClient()
  return () => queryClient.invalidateQueries({ queryKey: ['training'] })
}

// --------------------------------------------------------------------------
// Candidatures
// --------------------------------------------------------------------------
export function ApplicationsTab({ training }: { training: ManagedTraining }) {
  const refresh = useRefresh()
  const [status, setStatus] = useState('')
  const [rejecting, setRejecting] = useState<ManagerApplication | null>(null)
  const [note, setNote] = useState('')
  const applications = useQuery({ queryKey: ['training', 'applications', training.id, status], queryFn: () => trainingApi.applications(training.id, status) })
  const decide = useMutation({
    mutationFn: ({ id, action, text }: { id: string; action: string; text?: string }) => trainingApi.applicationAction(id, action, { note: text ?? '' }),
    onSuccess: async () => {
      setRejecting(null)
      setNote('')
      await refresh()
    },
  })

  return (
    <div className="space-y-4">
      <div className="max-w-xs">
        <Field label="Filtrer par statut">
          {({ inputId }) => (
            <SelectInput id={inputId} value={status} onChange={(e) => setStatus(e.target.value)}>
              <option value="">Toutes</option>
              <option value="PENDING">En attente</option>
              <option value="UNDER_REVIEW">En cours d’examen</option>
              <option value="ACCEPTED">Acceptées</option>
              <option value="WAITLISTED">Liste d’attente</option>
              <option value="REJECTED">Refusées</option>
              <option value="CANCELLED">Annulées</option>
            </SelectInput>
          )}
        </Field>
      </div>
      {decide.isError && <FormAlert tone="error">{errorMessage(decide.error)}</FormAlert>}
      {applications.isPending && <LoadingState />}
      {applications.isError && <ErrorState error={applications.error} onRetry={() => applications.refetch()} />}
      {applications.data?.length === 0 && <EmptyState icon={Users} title="Aucune candidature">Les candidatures des apprenants apparaîtront ici.</EmptyState>}
      <ul className="space-y-3">
        {applications.data?.map((application) => (
          <li key={application.id}>
            <Card className="space-y-2">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <h3 className="font-semibold text-primary-900">{application.learner.name}</h3>
                  {application.learner.phone_number && <p className="text-sm text-muted">{application.learner.phone_number}</p>}
                </div>
                <ApplicationStatusBadge status={application.status} />
              </div>
              <p className="whitespace-pre-line text-sm"><strong>Motivation :</strong> {application.motivation}</p>
              {application.experience && <p className="whitespace-pre-line text-sm"><strong>Expérience :</strong> {application.experience}</p>}
              {application.availability_note && <p className="text-sm"><strong>Disponibilités :</strong> {application.availability_note}</p>}
              <p className="text-xs text-muted">Reçue le {formatDate(application.created_at)}</p>
              <div className="flex flex-wrap gap-2">
                {DECISIONS.filter((action) => application.allowed_actions.includes(action)).map((action) => (
                  <Button
                    key={action}
                    variant={action === 'accept' ? 'primary' : 'secondary'}
                    disabled={decide.isPending}
                    onClick={() => (action === 'reject' ? setRejecting(application) : decide.mutate({ id: application.id, action }))}
                  >
                    {ACTION_LABELS[action]}
                  </Button>
                ))}
              </div>
            </Card>
          </li>
        ))}
      </ul>
      <ConfirmDialog open={rejecting !== null} title="Refuser cette candidature ?" confirmLabel="Refuser" danger busy={decide.isPending} onCancel={() => setRejecting(null)} onConfirm={() => rejecting && decide.mutate({ id: rejecting.id, action: 'reject', text: note })}>
        <Field label="Message au candidat" optional>
          {({ inputId }) => <TextArea id={inputId} rows={2} maxLength={255} value={note} onChange={(e) => setNote(e.target.value)} />}
        </Field>
      </ConfirmDialog>
    </div>
  )
}

// --------------------------------------------------------------------------
// Apprenants et suivi
// --------------------------------------------------------------------------
function LearnerRow({ application, training }: { application: ManagerApplication; training: ManagedTraining }) {
  const refresh = useRefresh()
  const [open, setOpen] = useState(false)
  const [remarks, setRemarks] = useState(application.trainer_remarks)
  const [picked, setPicked] = useState<Record<number, string>>({})
  const inProgress = training.status === 'IN_PROGRESS'
  const progress = useQuery({ queryKey: ['training', 'progress', application.id], queryFn: () => trainingApi.progress(application.id), enabled: open })
  const mark = useMutation({
    mutationFn: ({ module, completed }: { module: string; completed: boolean }) => trainingApi.markModule(application.id, module, completed),
    onSuccess: refresh,
  })
  const saveRemarks = useMutation({ mutationFn: () => trainingApi.setRemarks(application.id, remarks), onSuccess: refresh })
  const complete = useMutation({
    mutationFn: () => trainingApi.completeApplication(application.id, Object.entries(picked).map(([skill, level]) => ({ skill: Number(skill), level }))),
    onSuccess: refresh,
  })
  const issue = useMutation({ mutationFn: () => trainingApi.issueCertificate(application.id), onSuccess: refresh })
  const canComplete = application.allowed_actions.includes('complete')
  const error = mark.error ?? saveRemarks.error ?? complete.error ?? issue.error

  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="font-semibold text-primary-900">{application.learner.name}</h3>
          <p className="text-sm text-muted">{application.learner.phone_number}</p>
        </div>
        <div className="flex gap-1.5">
          {application.completed_at && <Badge tone="success">Fin validée</Badge>}
          {application.certificate_id && <Badge tone="accent">Attestation délivrée</Badge>}
        </div>
      </div>
      {application.progress && application.progress.percentage !== null ? (
        <ProgressBar value={application.progress.percentage} label={`Progression : ${application.progress.completed}/${application.progress.total} module(s)`} />
      ) : (
        <p className="text-xs text-muted">Aucun module disponible : pas de progression à calculer.</p>
      )}
      {application.attendance.sessions > 0 && (
        <p className="text-xs text-muted">Présences : {application.attendance.present} présent, {application.attendance.late} retard, {application.attendance.absent} absent sur {application.attendance.sessions} séance(s).</p>
      )}
      <Button variant="secondary" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? 'Masquer le suivi' : 'Ouvrir le suivi'}</Button>
      {open && (
        <div className="space-y-4 border-t border-line pt-3">
          {error && <FormAlert tone="error">{errorMessage(error)}</FormAlert>}
          <div className="space-y-2">
            <h4 className="text-sm font-semibold">Modules</h4>
            {progress.isPending && <p className="text-sm text-muted">Chargement…</p>}
            {progress.data?.modules.length === 0 && <p className="text-sm text-muted">Aucun module disponible.</p>}
            {progress.data?.modules.map((module) => (
              <Checkbox
                key={module.id}
                label={module.title}
                checked={Boolean(module.completed)}
                disabled={!inProgress || mark.isPending}
                onChange={(e) => mark.mutate({ module: module.id, completed: e.target.checked }, { onSuccess: () => progress.refetch() })}
              />
            ))}
            {!inProgress && <p className="text-xs text-muted">Le suivi des modules se fait une fois la formation démarrée.</p>}
          </div>
          <div className="space-y-2">
            <Field label="Remarques pédagogiques (visibles par l’apprenant)">
              {({ inputId }) => <TextArea id={inputId} rows={3} maxLength={2000} value={remarks} onChange={(e) => setRemarks(e.target.value)} />}
            </Field>
            <Button variant="secondary" disabled={saveRemarks.isPending} onClick={() => saveRemarks.mutate()}>Enregistrer les remarques</Button>
          </div>
          {canComplete && (
            <div className="space-y-2 rounded-xl bg-sand-50 p-3">
              <h4 className="text-sm font-semibold">Valider la fin de formation et les compétences acquises</h4>
              {training.skills_detail.length === 0 && <p className="text-xs text-muted">Aucune compétence enseignée n’est renseignée pour cette formation.</p>}
              {training.skills_detail.map((skill) => (
                <div key={skill.id} className="flex flex-wrap items-center gap-2">
                  <Checkbox
                    label={skill.name}
                    checked={skill.id in picked}
                    onChange={(e) => setPicked((current) => {
                      const next = { ...current }
                      if (e.target.checked) next[skill.id] = ''
                      else delete next[skill.id]
                      return next
                    })}
                  />
                  {skill.id in picked && (
                    <SelectInput aria-label={`Niveau atteint : ${skill.name}`} className="w-44" value={picked[skill.id]} onChange={(e) => setPicked({ ...picked, [skill.id]: e.target.value })}>
                      <option value="">Niveau non évalué</option>
                      {LEVELS.map((level) => <option key={level.value} value={level.value}>{level.label}</option>)}
                    </SelectInput>
                  )}
                </div>
              ))}
              <Button disabled={complete.isPending} onClick={() => complete.mutate()}>{application.completed_at ? 'Mettre à jour les compétences' : 'Valider la fin de formation'}</Button>
            </div>
          )}
          {application.allowed_actions.includes('issue_certificate') && (
            <Button disabled={issue.isPending} onClick={() => issue.mutate()}>Délivrer l’attestation</Button>
          )}
        </div>
      )}
    </Card>
  )
}

export function LearnersTab({ training }: { training: ManagedTraining }) {
  const applications = useQuery({ queryKey: ['training', 'applications', training.id, 'ACCEPTED'], queryFn: () => trainingApi.applications(training.id, 'ACCEPTED') })
  if (applications.isPending) return <LoadingState />
  if (applications.isError) return <ErrorState error={applications.error} onRetry={() => applications.refetch()} />
  if (applications.data.length === 0) return <EmptyState icon={Users} title="Aucun apprenant accepté">Acceptez des candidatures pour suivre vos apprenants.</EmptyState>
  return <ul className="space-y-3">{applications.data.map((application) => <li key={application.id}><LearnerRow application={application} training={training} /></li>)}</ul>
}

// --------------------------------------------------------------------------
// Modules
// --------------------------------------------------------------------------
function ModuleForm({ trainingId, module, onDone }: { trainingId: string; module?: TrainingModule; onDone: () => void }) {
  const refresh = useRefresh()
  const [title, setTitle] = useState(module?.title ?? '')
  const [description, setDescription] = useState(module?.description ?? '')
  const [objectives, setObjectives] = useState(module?.objectives ?? '')
  const [minutes, setMinutes] = useState(module?.estimated_minutes ? String(module.estimated_minutes) : '')
  const [resources, setResources] = useState(module?.resources ?? '')
  const [available, setAvailable] = useState(module ? module.status === 'AVAILABLE' : false)
  const save = useMutation({
    mutationFn: () => {
      const payload = { title, description, objectives, resources, estimated_minutes: minutes ? Number(minutes) : null, status: available ? ('AVAILABLE' as const) : ('DRAFT' as const) }
      return module ? trainingApi.updateModule(module.id, payload) : trainingApi.createModule(trainingId, payload)
    },
    onSuccess: async () => {
      await refresh()
      onDone()
    },
  })
  return (
    <form
      className="space-y-3 rounded-2xl border border-line bg-white p-4"
      onSubmit={(event) => {
        event.preventDefault()
        if (title.trim()) save.mutate()
      }}
    >
      <Field label="Titre du module">{({ inputId }) => <TextInput id={inputId} value={title} maxLength={160} onChange={(e) => setTitle(e.target.value)} />}</Field>
      <Field label="Description" optional>{({ inputId }) => <TextArea id={inputId} rows={2} value={description} onChange={(e) => setDescription(e.target.value)} />}</Field>
      <Field label="Objectifs" optional>{({ inputId }) => <TextArea id={inputId} rows={2} value={objectives} onChange={(e) => setObjectives(e.target.value)} />}</Field>
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Durée estimée (minutes)" optional>{({ inputId }) => <TextInput id={inputId} inputMode="numeric" value={minutes} onChange={(e) => setMinutes(e.target.value.replace(/\D/g, ''))} />}</Field>
        <Field label="Ressources (liens, matériel à prévoir)" optional>{({ inputId }) => <TextArea id={inputId} rows={2} value={resources} onChange={(e) => setResources(e.target.value)} />}</Field>
      </div>
      <Checkbox label="Disponible pour les apprenants (ils seront notifiés)" checked={available} onChange={(e) => setAvailable(e.target.checked)} />
      {save.isError && <FormAlert tone="error">{errorMessage(save.error)}</FormAlert>}
      <div className="flex gap-2">
        <Button type="submit" disabled={save.isPending || !title.trim()}>{module ? 'Enregistrer' : 'Ajouter le module'}</Button>
        <Button variant="ghost" onClick={onDone}>Annuler</Button>
      </div>
    </form>
  )
}

export function ModulesTab({ training }: { training: ManagedTraining }) {
  const refresh = useRefresh()
  const [editing, setEditing] = useState<string | 'new' | null>(null)
  const modules = useQuery({ queryKey: ['training', 'modules', training.id], queryFn: () => trainingApi.modules(training.id) })
  const reorder = useMutation({ mutationFn: (ids: string[]) => trainingApi.reorderModules(training.id, ids), onSuccess: refresh })
  const remove = useMutation({ mutationFn: (id: string) => trainingApi.deleteModule(id), onSuccess: refresh })
  const finishAll = useMutation({ mutationFn: (id: string) => trainingApi.completeModuleForAll(id), onSuccess: refresh })
  const list = modules.data ?? []
  const move = (index: number, delta: number) => {
    const ids = list.map((module) => module.id)
    ;[ids[index], ids[index + delta]] = [ids[index + delta], ids[index]]
    reorder.mutate(ids)
  }
  const error = reorder.error ?? remove.error ?? finishAll.error
  return (
    <div className="space-y-4">
      {error && <FormAlert tone="error">{errorMessage(error)}</FormAlert>}
      {finishAll.isSuccess && <FormAlert tone="success">{finishAll.data.updated} apprenant(s) mis à jour.</FormAlert>}
      {modules.isPending && <LoadingState />}
      {modules.isError && <ErrorState error={modules.error} onRetry={() => modules.refetch()} />}
      {modules.data?.length === 0 && editing !== 'new' && <EmptyState icon={ClipboardCheck} title="Aucun module">Découpez la formation en modules : la progression des apprenants sera calculée à partir de ceux qu’ils ont terminés.</EmptyState>}
      <ol className="space-y-3">
        {list.map((module, index) => (
          <li key={module.id}>
            {editing === module.id ? (
              <ModuleForm trainingId={training.id} module={module} onDone={() => setEditing(null)} />
            ) : (
              <Card className="space-y-2">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <h3 className="font-semibold text-primary-900">{module.position}. {module.title}</h3>
                  <Badge tone={module.status === 'AVAILABLE' ? 'success' : 'neutral'}>{module.status === 'AVAILABLE' ? 'Disponible' : 'Brouillon'}</Badge>
                </div>
                {module.description && <p className="text-sm text-muted">{module.description}</p>}
                <div className="flex flex-wrap gap-2">
                  <Button variant="ghost" aria-label="Monter" disabled={index === 0 || reorder.isPending} onClick={() => move(index, -1)}><ArrowUp aria-hidden="true" className="size-4" /></Button>
                  <Button variant="ghost" aria-label="Descendre" disabled={index === list.length - 1 || reorder.isPending} onClick={() => move(index, 1)}><ArrowDown aria-hidden="true" className="size-4" /></Button>
                  <Button variant="secondary" onClick={() => setEditing(module.id)}>Modifier</Button>
                  {training.status === 'IN_PROGRESS' && module.status === 'AVAILABLE' && <Button variant="secondary" disabled={finishAll.isPending} onClick={() => finishAll.mutate(module.id)}>Terminé pour tous</Button>}
                  <Button variant="ghost" disabled={remove.isPending} onClick={() => remove.mutate(module.id)}>Supprimer</Button>
                </div>
              </Card>
            )}
          </li>
        ))}
      </ol>
      {editing === 'new' ? <ModuleForm trainingId={training.id} onDone={() => setEditing(null)} /> : <Button onClick={() => setEditing('new')}>Ajouter un module</Button>}
    </div>
  )
}

// --------------------------------------------------------------------------
// Séances et présences
// --------------------------------------------------------------------------
function AttendancePanel({ training, session }: { training: ManagedTraining; session: string }) {
  const learners = useQuery({ queryKey: ['training', 'applications', training.id, 'ACCEPTED'], queryFn: () => trainingApi.applications(training.id, 'ACCEPTED') })
  const saved = useQuery({ queryKey: ['training', 'attendance', session], queryFn: () => trainingApi.attendance(session) })
  const [values, setValues] = useState<Record<string, string>>({})
  const save = useMutation({
    mutationFn: () => trainingApi.saveAttendance(session, (learners.data ?? []).map((a) => ({ application: a.id, status: values[a.id] ?? current(a.id) })).filter((r) => r.status)),
  })
  const current = (id: string) => saved.data?.results.find((row) => row.application === id)?.status ?? ''
  if (!learners.data || !saved.data) return <p className="text-sm text-muted">Chargement…</p>
  return (
    <div className="space-y-2 pt-2">
      {learners.data.map((application) => (
        <div key={application.id} className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-sm">{application.learner.name}</span>
          <SelectInput aria-label={`Présence de ${application.learner.name}`} className="w-44" value={values[application.id] ?? current(application.id)} onChange={(e) => setValues({ ...values, [application.id]: e.target.value })}>
            <option value="">Non pointé</option>
            {ATTENDANCE.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
          </SelectInput>
        </div>
      ))}
      {save.isError && <FormAlert tone="error">{errorMessage(save.error)}</FormAlert>}
      {save.isSuccess && <FormAlert tone="success">Présences enregistrées.</FormAlert>}
      <Button disabled={save.isPending} onClick={() => save.mutate()}>Enregistrer les présences</Button>
    </div>
  )
}

export function SessionsTab({ training }: { training: ManagedTraining }) {
  const refresh = useRefresh()
  const [date, setDate] = useState('')
  const [title, setTitle] = useState('')
  const [open, setOpen] = useState<string | null>(null)
  const sessions = useQuery({ queryKey: ['training', 'sessions', training.id], queryFn: () => trainingApi.sessions(training.id) })
  const create = useMutation({
    mutationFn: () => trainingApi.createSession(training.id, { date, title }),
    onSuccess: async () => {
      setDate('')
      setTitle('')
      await refresh()
    },
  })
  if (training.modality === 'ONLINE') return <FormAlert tone="info">Le suivi des présences concerne les formations présentielles ou hybrides.</FormAlert>
  const canRecord = training.status === 'IN_PROGRESS' || training.status === 'COMPLETED'
  return (
    <div className="space-y-4">
      <form
        className="grid gap-3 rounded-2xl border border-line bg-white p-4 sm:grid-cols-[10rem_1fr_auto] sm:items-end"
        onSubmit={(event) => {
          event.preventDefault()
          if (date) create.mutate()
        }}
      >
        <Field label="Date de la séance">{({ inputId }) => <TextInput id={inputId} type="date" value={date} onChange={(e) => setDate(e.target.value)} />}</Field>
        <Field label="Intitulé" optional>{({ inputId }) => <TextInput id={inputId} value={title} maxLength={120} onChange={(e) => setTitle(e.target.value)} />}</Field>
        <Button type="submit" disabled={create.isPending || !date}>Ajouter la séance</Button>
      </form>
      {create.isError && <FormAlert tone="error">{errorMessage(create.error)}</FormAlert>}
      {sessions.data?.length === 0 && <EmptyState icon={ClipboardCheck} title="Aucune séance">Ajoutez les séances de la formation pour pointer les présences.</EmptyState>}
      <ul className="space-y-3">
        {sessions.data?.map((session) => (
          <li key={session.id}>
            <Card className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-medium">{formatDate(session.date)}{session.title ? ` — ${session.title}` : ''}</p>
                <Button variant="secondary" disabled={!canRecord} onClick={() => setOpen(open === session.id ? null : session.id)}>{open === session.id ? 'Fermer' : 'Pointer les présences'}</Button>
              </div>
              {!canRecord && <p className="text-xs text-muted">Les présences s’enregistrent une fois la formation démarrée.</p>}
              {open === session.id && <AttendancePanel training={training} session={session.id} />}
            </Card>
          </li>
        ))}
      </ul>
    </div>
  )
}
