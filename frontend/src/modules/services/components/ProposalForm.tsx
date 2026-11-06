import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Paperclip } from 'lucide-react'
import { useRef, useState } from 'react'
import { Button } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Field, FormAlert, TextArea, TextInput } from '../../../components/ui/Form'
import { useZodForm } from '../../../hooks/useZodForm'
import type { Proposal } from '../../../types/services'
import { applyApiErrors } from '../../auth/formErrors'
import { proposalsApi, type ProposalPayload } from '../api'
import { formatFileSize } from '../labels'
import { proposalSchema, type ProposalFormValues } from '../schemas'

const FIELDS = ['description', 'amount', 'delay_days', 'available_from', 'conditions', 'valid_until']

function toValues(proposal?: Proposal): ProposalFormValues {
  return {
    description: proposal?.description ?? '',
    amount: proposal ? String(proposal.amount) : '',
    delay_days: proposal ? String(proposal.delay_days) : '',
    available_from: proposal?.available_from ?? '',
    conditions: proposal?.conditions ?? '',
    valid_until: proposal?.valid_until ?? '',
  }
}

/** Formulaire de devis : création (sur une demande) ou modification d'une proposition en attente. */
export function ProposalForm({
  requestId,
  proposal,
  onDone,
}: {
  requestId: string
  proposal?: Proposal
  onDone?: () => void
}) {
  const queryClient = useQueryClient()
  const form = useZodForm(proposalSchema, { defaultValues: toValues(proposal) })
  const { register, handleSubmit, setError, formState } = form
  const { errors } = formState
  const [file, setFile] = useState<File | null>(null)
  const [globalError, setGlobalError] = useState<string | null>(null)
  const fileInput = useRef<HTMLInputElement>(null)

  const save = useMutation({
    mutationFn: async (values: ProposalFormValues) => {
      const payload: ProposalPayload = {
        description: values.description,
        amount: Number(values.amount),
        delay_days: Number(values.delay_days),
        available_from: values.available_from || null,
        conditions: values.conditions,
        valid_until: values.valid_until || null,
      }
      const saved = proposal
        ? await proposalsApi.update(proposal.id, payload)
        : await proposalsApi.create(requestId, payload)
      if (file) await proposalsApi.upload(saved.id, file)
      return saved
    },
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['proposals'] }),
        queryClient.invalidateQueries({ queryKey: ['requests'] }),
      ])
      onDone?.()
    },
    onError: (error) => setGlobalError(applyApiErrors(error, setError, {}, FIELDS)),
  })

  return (
    <Card>
      <form
        noValidate
        className="space-y-4"
        onSubmit={handleSubmit((values) => {
          setGlobalError(null)
          save.mutate(values)
        })}
      >
        <h2 className="text-lg font-semibold text-primary-900">{proposal ? 'Modifier ma proposition' : 'Envoyer ma proposition'}</h2>
        <Field label="Description de votre solution" error={errors.description?.message} hint="Matériaux, méthode, ce qui est inclus…">
          {({ inputId, describedBy, invalid }) => (
            <TextArea id={inputId} rows={4} aria-describedby={describedBy} aria-invalid={invalid} {...register('description')} />
          )}
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Montant proposé (FCFA)" error={errors.amount?.message}>
            {({ inputId, describedBy, invalid }) => (
              <TextInput id={inputId} inputMode="numeric" aria-describedby={describedBy} aria-invalid={invalid} {...register('amount')} />
            )}
          </Field>
          <Field label="Délai de réalisation (jours)" error={errors.delay_days?.message}>
            {({ inputId, describedBy, invalid }) => (
              <TextInput id={inputId} inputMode="numeric" aria-describedby={describedBy} aria-invalid={invalid} {...register('delay_days')} />
            )}
          </Field>
          <Field label="Disponible à partir du" optional error={errors.available_from?.message}>
            {({ inputId, invalid }) => <TextInput id={inputId} type="date" aria-invalid={invalid} {...register('available_from')} />}
          </Field>
          <Field label="Proposition valable jusqu’au" optional error={errors.valid_until?.message}>
            {({ inputId, invalid }) => <TextInput id={inputId} type="date" aria-invalid={invalid} {...register('valid_until')} />}
          </Field>
        </div>
        <Field label="Conditions" optional error={errors.conditions?.message} hint="Acompte, fournitures, déplacement…">
          {({ inputId, invalid }) => <TextArea id={inputId} rows={3} aria-invalid={invalid} {...register('conditions')} />}
        </Field>

        <div className="space-y-2">
          <input
            ref={fileInput}
            type="file"
            accept="image/jpeg,image/png,image/webp,application/pdf"
            className="sr-only"
            aria-label="Joindre un document au devis"
            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
          />
          <Button variant="secondary" onClick={() => fileInput.current?.click()}>
            <Paperclip aria-hidden="true" className="size-4" />
            {file ? 'Changer le document' : 'Joindre un devis (PDF ou image)'}
          </Button>
          {file && (
            <p className="text-sm text-muted">
              {file.name} ({formatFileSize(file.size)})
            </p>
          )}
        </div>

        {globalError && <FormAlert tone="error">{globalError}</FormAlert>}
        <div className="flex gap-2">
          <Button type="submit" disabled={save.isPending}>
            {save.isPending ? 'Envoi…' : proposal ? 'Enregistrer' : 'Envoyer la proposition'}
          </Button>
          {onDone && (
            <Button variant="ghost" onClick={onDone}>
              Annuler
            </Button>
          )}
        </div>
      </form>
    </Card>
  )
}
