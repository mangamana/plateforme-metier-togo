import { useMutation, useQueryClient } from '@tanstack/react-query'
import { BookOpen, CalendarDays, Clock, Flag, MapPin, Target, Users } from 'lucide-react'
import { useState } from 'react'
import { Link, useLocation, useParams } from 'react-router'
import { z } from 'zod'
import { ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { ReputationLine } from '../../../components/common/Rating'
import { ConfirmDialog } from '../../../components/common/ConfirmDialog'
import { Badge } from '../../../components/ui/Badge'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { Field, FormAlert, SelectInput, TextArea, TextInput } from '../../../components/ui/Form'
import { useZodForm } from '../../../hooks/useZodForm'
import { paths } from '../../../routes/paths'
import { formatDate } from '../../../utils/format'
import { errorMessage } from '../../../utils/errors'
import { applyApiErrors } from '../../auth/formErrors'
import { useAuth } from '../../auth/useAuth'
import { trainingApi, useTrainingDetail } from '../api'
import { ActivateRole } from '../components/ActivateRole'
import { ApplicationStatusBadge } from '../components/TrainingCard'
import { priceLabel } from '../labels'
import { trainingLinks } from '../links'
import type { TrainingDetail } from '../../../types/training'

const schema = z.object({
  motivation: z.string().trim().min(10, 'Expliquez votre motivation (10 caractères minimum).').max(2000),
  experience: z.string().trim().max(1500),
  availability_note: z.string().trim().max(255),
})

function Section({ title, icon, children }: { title: string; icon?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section className="space-y-2">
      <h2 className="flex items-center gap-2 text-lg font-semibold text-primary-900">
        {icon}
        {title}
      </h2>
      <div className="whitespace-pre-line text-sm leading-relaxed">{children}</div>
    </section>
  )
}

function ApplyForm({ training }: { training: TrainingDetail }) {
  const queryClient = useQueryClient()
  const form = useZodForm(schema, { defaultValues: { motivation: '', experience: '', availability_note: '' } })
  const [error, setError] = useState<string | null>(null)
  const apply = useMutation({
    mutationFn: trainingApi.apply.bind(null, training.id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['training'] }),
    onError: (e) => setError(applyApiErrors(e, form.setError, {}, ['motivation', 'experience', 'availability_note'])),
  })
  const { errors } = form.formState
  return (
    <form
      noValidate
      className="space-y-3"
      onSubmit={form.handleSubmit((values) => {
        setError(null)
        apply.mutate(values)
      })}
    >
      <h3 className="text-lg font-semibold text-primary-900">Postuler à cette formation</h3>
      <Field label="Pourquoi souhaitez-vous suivre cette formation ?" error={errors.motivation?.message}>
        {({ inputId, describedBy, invalid }) => <TextArea id={inputId} rows={4} aria-describedby={describedBy} aria-invalid={invalid} {...form.register('motivation')} />}
      </Field>
      <Field label="Votre expérience dans ce domaine" optional error={errors.experience?.message}>
        {({ inputId }) => <TextArea id={inputId} rows={2} {...form.register('experience')} />}
      </Field>
      <Field label="Vos disponibilités" optional error={errors.availability_note?.message}>
        {({ inputId }) => <TextInput id={inputId} maxLength={255} {...form.register('availability_note')} />}
      </Field>
      {error && <FormAlert tone="error">{error}</FormAlert>}
      <Button type="submit" size="lg" disabled={apply.isPending} className="w-full sm:w-auto">
        {apply.isPending ? 'Envoi…' : 'Envoyer ma candidature'}
      </Button>
    </form>
  )
}

function ApplyPanel({ training }: { training: TrainingDetail }) {
  const { status, user } = useAuth()
  const location = useLocation()
  if (training.my_application) {
    return (
      <div className="space-y-2">
        <p className="text-sm text-muted">Votre candidature :</p>
        <ApplicationStatusBadge status={training.my_application.status} />
        <div>
          <ButtonLink to={trainingLinks.learnerTraining(training.id)} variant="secondary">
            Suivre ma candidature
          </ButtonLink>
        </div>
      </div>
    )
  }
  if (training.apply_blocked_reason) return <FormAlert tone="info">{training.apply_blocked_reason}</FormAlert>
  if (status !== 'authenticated') {
    return (
      <div className="space-y-3">
        <p className="text-sm text-muted">Connectez-vous pour postuler.</p>
        <ButtonLink to={paths.login} state={{ from: location.pathname }} size="lg">
          Se connecter pour postuler
        </ButtonLink>
      </div>
    )
  }
  if (!user?.phone_verified) {
    return (
      <FormAlert tone="info">
        Vérifiez d’abord votre numéro de téléphone pour postuler.{' '}
        <Link to={paths.phoneVerification} className="font-semibold underline">
          Vérifier mon numéro
        </Link>
      </FormAlert>
    )
  }
  if (!user.roles.some((role) => role.code === 'LEARNER')) {
    return (
      <div className="space-y-2">
        <p className="text-sm text-muted">Pour postuler, activez le rôle « Apprenant » (immédiat et gratuit).</p>
        <ActivateRole role="LEARNER" label="Activer le rôle Apprenant" />
      </div>
    )
  }
  return <ApplyForm training={training} />
}

function ReportButton({ id }: { id: string }) {
  const { status } = useAuth()
  const [open, setOpen] = useState(false)
  const [reason, setReason] = useState('MISLEADING')
  const [details, setDetails] = useState('')
  const [done, setDone] = useState(false)
  const report = useMutation({ mutationFn: () => trainingApi.report(id, { reason, details }), onSuccess: () => { setOpen(false); setDone(true) } })
  if (status !== 'authenticated') return null
  if (done) return <p className="text-sm text-success">Merci, votre signalement sera examiné par l’administration.</p>
  return (
    <>
      <Button variant="ghost" className="min-h-9 text-sm" onClick={() => setOpen(true)}>
        <Flag aria-hidden="true" className="size-4" />
        Signaler cette formation
      </Button>
      <ConfirmDialog open={open} title="Signaler cette formation" confirmLabel="Envoyer" busy={report.isPending} onCancel={() => setOpen(false)} onConfirm={() => report.mutate()}>
        <Field label="Motif">
          {({ inputId }) => (
            <SelectInput id={inputId} value={reason} onChange={(e) => setReason(e.target.value)}>
              <option value="MISLEADING">Annonce trompeuse</option>
              <option value="FRAUD">Tentative d’arnaque</option>
              <option value="INAPPROPRIATE">Contenu inapproprié</option>
              <option value="OTHER">Autre</option>
            </SelectInput>
          )}
        </Field>
        <Field label="Précisions" optional>
          {({ inputId }) => <TextArea id={inputId} rows={3} maxLength={1000} value={details} onChange={(e) => setDetails(e.target.value)} />}
        </Field>
        {report.isError && <FormAlert tone="error">{errorMessage(report.error)}</FormAlert>}
      </ConfirmDialog>
    </>
  )
}

export function TrainingDetailPage() {
  const { id } = useParams()
  const training = useTrainingDetail(id)

  if (training.isPending) return <LoadingState label="Chargement de la formation…" />
  if (training.isError) {
    return (
      <Container className="max-w-3xl space-y-4 py-10">
        <ErrorState error={training.error} onRetry={() => training.refetch()} />
        <ButtonLink to={paths.trainings} variant="secondary">
          Retour au catalogue
        </ButtonLink>
      </Container>
    )
  }
  const t = training.data
  return (
    <Container className="grid max-w-5xl gap-6 py-8 lg:grid-cols-[1fr_22rem]">
      <div className="space-y-6">
        <div>
          <ButtonLink to={paths.trainings} variant="ghost" className="-ml-3">
            ← Formations
          </ButtonLink>
          {t.cover_image && <img src={t.cover_image} alt="" className="mt-2 max-h-72 w-full rounded-2xl object-cover" />}
          <div className="mt-3 flex flex-wrap gap-1.5">
            <Badge tone="primary">{t.category.name}</Badge>
            <Badge>{t.level_label}</Badge>
            <Badge>{t.training_type_label}</Badge>
            <Badge>{t.modality_label}</Badge>
          </div>
          <h1 className="mt-2 text-2xl font-bold text-primary-900">{t.title}</h1>
          <p className="mt-1 text-sm text-muted">
            Par{' '}
            {t.center ? (
              <Link to={trainingLinks.center(t.center.slug)} className="font-medium text-primary-800 hover:underline">
                {t.center.name}
              </Link>
            ) : (
              <Link to={trainingLinks.trainer(t.trainer.id)} className="font-medium text-primary-800 hover:underline">
                {t.trainer.name}
              </Link>
            )}
          </p>
        </div>

        <Section title="Présentation">{t.description}</Section>
        {t.objectives && <Section title="Objectifs pédagogiques" icon={<Target aria-hidden="true" className="size-5" />}>{t.objectives}</Section>}
        {t.skills_detail.length > 0 && (
          <section className="space-y-2">
            <h2 className="text-lg font-semibold text-primary-900">Compétences enseignées</h2>
            <ul className="flex flex-wrap gap-1.5">
              {t.skills_detail.map((skill) => (
                <li key={skill.id}>
                  <Badge tone="accent">{skill.name}</Badge>
                </li>
              ))}
            </ul>
          </section>
        )}
        {t.prerequisites && <Section title="Prérequis">{t.prerequisites}</Section>}
        <Section title="Programme détaillé" icon={<BookOpen aria-hidden="true" className="size-5" />}>{t.program}</Section>
        {t.conditions && <Section title="Conditions d’inscription">{t.conditions}</Section>}
        {t.images.length > 0 && (
          <ul className="grid gap-2 sm:grid-cols-2">
            {t.images.map((src) => (
              <li key={src}>
                <img src={src} alt="" loading="lazy" className="h-44 w-full rounded-xl object-cover" />
              </li>
            ))}
          </ul>
        )}
        <Card className="space-y-2">
          <h2 className="text-lg font-semibold text-primary-900">Le formateur</h2>
          <p className="font-medium">{t.trainer.name}{t.trainer.teaching_years ? ` · ${t.trainer.teaching_years} ans d’enseignement` : ''}</p>
          {t.trainer.presentation && <p className="text-sm text-muted">{t.trainer.presentation}</p>}
          {t.trainer.reputation && <ReputationLine reputation={t.trainer.reputation} />}
          <div className="flex flex-wrap gap-2 pt-1">
            <ButtonLink to={trainingLinks.trainer(t.trainer.id)} variant="secondary">Voir le profil du formateur</ButtonLink>
            {t.trainer.professional_slug && (
              <ButtonLink to={`/professionnels/${t.trainer.professional_slug}`} variant="ghost">Portfolio et avis</ButtonLink>
            )}
          </div>
        </Card>
        <ReportButton id={t.id} />
      </div>

      <aside className="space-y-4 lg:sticky lg:top-20 lg:self-start">
        <Card className="space-y-3">
          <p className="text-3xl font-bold text-primary-800">{priceLabel(t.price, t.is_free)}</p>
          <ul className="space-y-1.5 text-sm">
            <li className="flex items-center gap-2"><CalendarDays aria-hidden="true" className="size-4 text-muted" />Du {formatDate(t.start_date)} au {formatDate(t.end_date)}</li>
            <li className="flex items-center gap-2"><Clock aria-hidden="true" className="size-4 text-muted" />{[t.duration_label, t.duration_hours ? `${t.duration_hours} heures` : ''].filter(Boolean).join(' · ') || 'Durée non précisée'}</li>
            {(t.address || t.location_label) && <li className="flex items-start gap-2"><MapPin aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-muted" />{[t.address, t.location_label].filter(Boolean).join(' — ')}</li>}
            <li className="flex items-center gap-2"><Users aria-hidden="true" className="size-4 text-muted" />{t.seats_left} place{t.seats_left > 1 ? 's' : ''} sur {t.capacity}</li>
            {t.registration_deadline && <li className="text-muted">Inscriptions jusqu’au {formatDate(t.registration_deadline)}</li>}
          </ul>
          <ApplyPanel training={t} />
          <p className="text-xs text-muted">Aucun paiement n’est géré par la plateforme : les modalités se règlent avec l’organisme de formation.</p>
        </Card>
      </aside>
    </Container>
  )
}
