import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Award, BookOpenCheck, CheckCircle2, Circle, GraduationCap } from 'lucide-react'
import { useState } from 'react'
import { useParams } from 'react-router'
import { AttachmentLink } from '../../../components/common/AuthFile'
import { ConfirmDialog } from '../../../components/common/ConfirmDialog'
import { EmptyState, ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Badge } from '../../../components/ui/Badge'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { FormAlert } from '../../../components/ui/Form'
import { ProgressBar } from '../../../components/ui/ProgressBar'
import { paths } from '../../../routes/paths'
import type { Application, TrainingProgress } from '../../../types/training'
import { errorMessage } from '../../../utils/errors'
import { formatDate } from '../../../utils/format'
import { ActivateRole } from '../components/ActivateRole'
import { ApplicationStatusBadge, TrainingStatusBadge } from '../components/TrainingCard'
import { trainingApi } from '../api'
import { CERTIFICATE_NOTICE } from '../labels'
import { trainingLinks } from '../links'
import { useAuth } from '../../auth/useAuth'

function LearnerGate({ children }: { children: React.ReactNode }) {
  const { user } = useAuth()
  if (user?.roles.some((role) => role.code === 'LEARNER')) return <>{children}</>
  return (
    <Container className="max-w-xl space-y-4 py-16 text-center">
      <GraduationCap aria-hidden="true" className="mx-auto size-12 text-primary-700" />
      <h1 className="text-2xl font-bold text-primary-900">Espace apprenant</h1>
      <p className="text-muted">Activez le rôle « Apprenant » pour postuler à des formations et suivre votre progression.</p>
      <div className="flex justify-center">
        <ActivateRole role="LEARNER" label="Activer le rôle Apprenant" />
      </div>
    </Container>
  )
}

function Progress({ progress }: { progress: TrainingProgress | null }) {
  if (!progress) return null
  if (progress.percentage === null) return <p className="text-xs text-muted">Aucun module défini pour l’instant : pas encore de progression.</p>
  return <ProgressBar value={progress.percentage} label={`Progression : ${progress.completed} module(s) sur ${progress.total}`} />
}

function ApplicationRow({ application }: { application: Application }) {
  const t = application.training
  return (
    <Card className="space-y-2">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h3 className="font-semibold text-primary-900">{t.title}</h3>
        <ApplicationStatusBadge status={application.status} />
      </div>
      <p className="text-sm text-muted">
        {t.provider_name} · {formatDate(t.start_date)} → {formatDate(t.end_date)} · <TrainingStatusBadge status={t.status} />
      </p>
      {application.status === 'WAITLISTED' && application.waitlist_position && (
        <p className="text-sm">Position sur la liste d’attente : {application.waitlist_position}</p>
      )}
      {application.decision_note && <p className="text-sm text-muted">Message du formateur : {application.decision_note}</p>}
      <Progress progress={application.progress} />
      {application.acquired_skills.length > 0 && (
        <p className="text-sm">
          Compétences acquises : {application.acquired_skills.map((skill) => skill.skill_name).join(', ')}
        </p>
      )}
      <ButtonLink to={trainingLinks.learnerTraining(t.id)} variant="secondary">
        Voir le suivi
      </ButtonLink>
    </Card>
  )
}

/** Tableau de bord apprenant : « Mes apprentissages » (acceptées) puis « Mes candidatures ». */
export function LearnerDashboardPage() {
  return (
    <LearnerGate>
      <LearnerDashboard />
    </LearnerGate>
  )
}

function LearnerDashboard() {
  const applications = useQuery({ queryKey: ['training', 'my-applications'], queryFn: () => trainingApi.myApplications({ page_size: 50 }) })
  const rows = applications.data?.results ?? []
  const learning = rows.filter((row) => row.status === 'ACCEPTED')
  const others = rows.filter((row) => row.status !== 'ACCEPTED')
  return (
    <>
      <Container className="max-w-4xl space-y-8 py-8">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-sm font-medium text-accent-700">Espace apprenant</p>
            <h1 className="text-2xl font-bold text-primary-900">Mes formations</h1>
          </div>
          <div className="flex flex-wrap gap-2">
            <ButtonLink to={paths.trainings}>Trouver une formation</ButtonLink>
            <ButtonLink to={paths.mySkills} variant="secondary">Mes compétences</ButtonLink>
            <ButtonLink to={paths.myCertificates} variant="secondary">Mes attestations</ButtonLink>
          </div>
        </div>
        {applications.isPending && <LoadingState label="Chargement de vos formations…" />}
        {applications.isError && <ErrorState error={applications.error} onRetry={() => applications.refetch()} />}
        {applications.data && rows.length === 0 && (
          <EmptyState icon={BookOpenCheck} title="Aucune formation pour le moment" action={<ButtonLink to={paths.trainings}>Parcourir le catalogue</ButtonLink>}>
            Postulez à une formation : vos candidatures et votre progression apparaîtront ici.
          </EmptyState>
        )}
        {learning.length > 0 && (
          <section aria-labelledby="learning" className="space-y-3">
            <h2 id="learning" className="text-lg font-semibold text-primary-900">Mes apprentissages</h2>
            {learning.map((row) => <ApplicationRow key={row.id} application={row} />)}
          </section>
        )}
        {others.length > 0 && (
          <section aria-labelledby="applications" className="space-y-3">
            <h2 id="applications" className="text-lg font-semibold text-primary-900">Mes candidatures</h2>
            {others.map((row) => <ApplicationRow key={row.id} application={row} />)}
          </section>
        )}
      </Container>
    </>
  )
}

/** Détail du suivi pédagogique d'une formation pour l'apprenant. */
export function LearnerTrainingPage() {
  return (
    <LearnerGate>
      <LearnerTraining />
    </LearnerGate>
  )
}

function LearnerTraining() {
  const { id } = useParams()
  const queryClient = useQueryClient()
  const [confirm, setConfirm] = useState(false)
  const applications = useQuery({ queryKey: ['training', 'my-applications'], queryFn: () => trainingApi.myApplications({ page_size: 50 }) })
  const application = applications.data?.results.find((row) => row.training.id === id)
  const progress = useQuery({
    queryKey: ['training', 'progress', application?.id],
    queryFn: () => trainingApi.progress(application!.id),
    enabled: application?.status === 'ACCEPTED',
  })
  const cancel = useMutation({
    mutationFn: () => trainingApi.applicationAction(application!.id, 'cancel'),
    onSuccess: async () => {
      setConfirm(false)
      await queryClient.invalidateQueries({ queryKey: ['training'] })
    },
  })

  if (applications.isPending) return <LoadingState />
  if (applications.isError) return <Container className="py-8"><ErrorState error={applications.error} onRetry={() => applications.refetch()} /></Container>
  if (!application) {
    return (
      <Container className="max-w-xl space-y-4 py-16 text-center">
        <h1 className="text-2xl font-bold text-primary-900">Candidature introuvable</h1>
        <p className="text-muted">Vous n’avez pas de candidature pour cette formation.</p>
        <ButtonLink to={paths.learnerSpace}>Mes formations</ButtonLink>
      </Container>
    )
  }
  const t = application.training
  return (
    <Container className="max-w-3xl space-y-6 py-8">
      <div>
        <ButtonLink to={paths.learnerSpace} variant="ghost" className="-ml-3">← Mes formations</ButtonLink>
        <h1 className="text-2xl font-bold text-primary-900">{t.title}</h1>
        <p className="text-sm text-muted">{t.provider_name} · du {formatDate(t.start_date)} au {formatDate(t.end_date)}</p>
        <div className="mt-2 flex gap-2"><ApplicationStatusBadge status={application.status} /><TrainingStatusBadge status={t.status} /></div>
      </div>
      {application.decision_note && <FormAlert tone="info">Message du formateur : {application.decision_note}</FormAlert>}
      {cancel.isError && <FormAlert tone="error">{errorMessage(cancel.error)}</FormAlert>}

      {application.status === 'ACCEPTED' && (
        <Card className="space-y-4">
          <h2 className="text-lg font-semibold text-primary-900">Suivi pédagogique</h2>
          {progress.isPending && <p className="text-sm text-muted">Chargement…</p>}
          {progress.data && (
            <>
              <Progress progress={progress.data.progress} />
              <ol className="space-y-2">
                {progress.data.modules.map((module) => (
                  <li key={module.id} className="flex items-start gap-2 text-sm">
                    {module.completed ? <CheckCircle2 aria-label="Terminé" className="mt-0.5 size-5 shrink-0 text-success" /> : <Circle aria-label="Pas encore terminé" className="mt-0.5 size-5 shrink-0 text-muted" />}
                    <span>
                      <strong>{module.title}</strong>
                      {module.estimated_minutes ? <span className="text-muted"> · {module.estimated_minutes} min</span> : null}
                      {module.description && <span className="block text-muted">{module.description}</span>}
                      {module.resources && <span className="block whitespace-pre-line text-muted">{module.resources}</span>}
                    </span>
                  </li>
                ))}
                {progress.data.modules.length === 0 && <li className="text-sm text-muted">Le formateur n’a pas encore publié de module.</li>}
              </ol>
              {progress.data.attendance.sessions > 0 && (
                <p className="text-sm text-muted">
                  Présences : {progress.data.attendance.present} présent(s), {progress.data.attendance.late} retard(s), {progress.data.attendance.absent} absence(s) sur {progress.data.attendance.sessions} séance(s).
                </p>
              )}
            </>
          )}
          {application.trainer_remarks && (
            <div className="rounded-xl bg-sand-50 p-3 text-sm"><p className="font-medium">Remarques du formateur</p><p className="whitespace-pre-line">{application.trainer_remarks}</p></div>
          )}
        </Card>
      )}

      {application.acquired_skills.length > 0 && (
        <Card className="space-y-2">
          <h2 className="text-lg font-semibold text-primary-900">Compétences acquises</h2>
          <ul className="flex flex-wrap gap-1.5">
            {application.acquired_skills.map((skill) => <li key={skill.id}><Badge tone="success">{skill.skill_name}{skill.level_label ? ` · ${skill.level_label}` : ''}</Badge></li>)}
          </ul>
        </Card>
      )}
      {application.certificate_id && (
        <Card className="space-y-2">
          <h2 className="text-lg font-semibold text-primary-900">Attestation</h2>
          <AttachmentLink path={`/training-certificates/${application.certificate_id}/download/`} name={`attestation-${t.slug}.pdf`} />
          <p className="text-xs text-muted">{CERTIFICATE_NOTICE}</p>
        </Card>
      )}
      <div className="flex flex-wrap gap-2">
        <ButtonLink to={trainingLinks.detail(t.id)} variant="secondary">Voir l’annonce</ButtonLink>
        {application.allowed_actions.includes('cancel') && <Button variant="secondary" onClick={() => setConfirm(true)}>Annuler ma candidature</Button>}
      </div>
      <ConfirmDialog open={confirm} title="Annuler votre candidature ?" confirmLabel="Annuler ma candidature" danger busy={cancel.isPending} onCancel={() => setConfirm(false)} onConfirm={() => cancel.mutate()}>
        <p>Votre place sera libérée. Vous pourrez postuler de nouveau tant que les inscriptions sont ouvertes.</p>
      </ConfirmDialog>
    </Container>
  )
}

export function MySkillsPage() {
  return (
    <LearnerGate>
      <MySkills />
    </LearnerGate>
  )
}

function MySkills() {
  const queryClient = useQueryClient()
  const skills = useQuery({ queryKey: ['training', 'skills'], queryFn: trainingApi.acquiredSkills })
  const toggle = useMutation({
    mutationFn: ({ id, value }: { id: number; value: boolean }) => trainingApi.setSkillVisibility(id, value),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['training', 'skills'] }),
  })
  return (
    <>
      <Container className="max-w-3xl space-y-6 py-8">
        <div>
          <ButtonLink to={paths.learnerSpace} variant="ghost" className="-ml-3">← Mes formations</ButtonLink>
          <h1 className="text-2xl font-bold text-primary-900">Mes compétences acquises</h1>
          <p className="text-sm text-muted">Compétences validées par vos formateurs. Elles s’ajoutent à celles que vous déclarez, sans les remplacer.</p>
        </div>
        {skills.isPending && <LoadingState />}
        {skills.isError && <ErrorState error={skills.error} onRetry={() => skills.refetch()} />}
        {skills.data?.length === 0 && <EmptyState icon={Award} title="Aucune compétence validée pour le moment">Elles apparaissent ici lorsqu’un formateur valide votre fin de formation.</EmptyState>}
        <ul className="space-y-3">
          {skills.data?.map((skill) => (
            <li key={skill.id}>
              <Card className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="font-semibold">{skill.skill_name}{skill.level_label ? ` · ${skill.level_label}` : ''}</p>
                  <p className="text-sm text-muted">{skill.training_title} · {skill.provider_name} · {formatDate(skill.acquired_at)}</p>
                </div>
                <label className="flex min-h-11 cursor-pointer items-center gap-2 text-sm">
                  <input type="checkbox" className="size-5 accent-primary-700" checked={skill.is_public} disabled={toggle.isPending} onChange={(e) => toggle.mutate({ id: skill.id, value: e.target.checked })} />
                  Afficher sur mon profil public
                </label>
              </Card>
            </li>
          ))}
        </ul>
      </Container>
    </>
  )
}

export function MyCertificatesPage() {
  return (
    <LearnerGate>
      <MyCertificates />
    </LearnerGate>
  )
}

function MyCertificates() {
  const certificates = useQuery({ queryKey: ['training', 'certificates'], queryFn: trainingApi.certificates })
  return (
    <>
      <Container className="max-w-3xl space-y-6 py-8">
        <div>
          <ButtonLink to={paths.learnerSpace} variant="ghost" className="-ml-3">← Mes formations</ButtonLink>
          <h1 className="text-2xl font-bold text-primary-900">Mes attestations</h1>
          <p className="text-sm text-muted">{CERTIFICATE_NOTICE}</p>
        </div>
        {certificates.isPending && <LoadingState />}
        {certificates.isError && <ErrorState error={certificates.error} onRetry={() => certificates.refetch()} />}
        {certificates.data?.length === 0 && <EmptyState icon={Award} title="Aucune attestation disponible">Votre formateur peut vous délivrer une attestation une fois votre fin de formation validée.</EmptyState>}
        <ul className="space-y-3">
          {certificates.data?.map((certificate) => (
            <li key={certificate.id}>
              <Card className="space-y-2">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <h2 className="font-semibold text-primary-900">{certificate.training_title}</h2>
                  {certificate.is_valid ? <Badge tone="success">Valide</Badge> : <Badge tone="danger">Annulée</Badge>}
                </div>
                <p className="text-sm text-muted">{certificate.provider_name} · délivrée le {formatDate(certificate.issued_at)} · identifiant <strong>{certificate.code}</strong></p>
                <div className="flex flex-wrap gap-2">
                  <AttachmentLink path={certificate.download_path} name={`attestation-${certificate.code}.pdf`} />
                  <ButtonLink to={trainingLinks.verify(certificate.code)} variant="ghost">Page de vérification</ButtonLink>
                </div>
              </Card>
            </li>
          ))}
        </ul>
      </Container>
    </>
  )
}
