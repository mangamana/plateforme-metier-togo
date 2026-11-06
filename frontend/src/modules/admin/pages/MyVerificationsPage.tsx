import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BadgeCheck } from 'lucide-react'
import { useState } from 'react'
import { AttachmentLink } from '../../../components/common/AuthFile'
import { EmptyState, ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Badge } from '../../../components/ui/Badge'
import { Button } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Field, FormAlert, SelectInput, TextArea } from '../../../components/ui/Form'
import type { VerificationItem, VerificationStatus } from '../../../types/admin'
import { errorMessage } from '../../../utils/errors'
import { myVerificationsApi } from '../api'
import { PageHeader } from '../AdminKit'
import { when } from '../when'

const TONES: Record<VerificationStatus, 'neutral' | 'success' | 'warning' | 'danger'> = {
  PENDING: 'warning',
  IN_REVIEW: 'warning',
  INFO_REQUESTED: 'warning',
  VALIDATED: 'success',
  REJECTED: 'danger',
  SUSPENDED: 'danger',
}

const KINDS = [
  { value: 'IDENTITY', label: 'Identité' },
  { value: 'ACTIVITY', label: 'Activité professionnelle' },
]

function VerificationCard({ item }: { item: VerificationItem }) {
  const queryClient = useQueryClient()
  const [message, setMessage] = useState('')
  const refresh = () => queryClient.invalidateQueries({ queryKey: ['my-verifications'] })
  const upload = useMutation({
    mutationFn: (file: File) => myVerificationsApi.upload(item.id, file),
    onSuccess: refresh,
  })
  const respond = useMutation({
    mutationFn: () => myVerificationsApi.respond(item.id, message),
    onSuccess: () => {
      setMessage('')
      return refresh()
    },
  })
  const canUpload = item.status === 'PENDING' || item.status === 'INFO_REQUESTED'

  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-semibold text-ink">{item.kind_label}</h2>
        <Badge tone={TONES[item.status]}>{item.status_label}</Badge>
      </div>
      <p className="text-sm text-muted">Demande du {when(item.created_at)}</p>
      {item.status === 'INFO_REQUESTED' && item.requested_info && (
        <FormAlert tone="info">L’équipe vous demande : {item.requested_info}</FormAlert>
      )}
      {(item.status === 'REJECTED' || item.status === 'SUSPENDED') && item.decision_note && (
        <FormAlert tone="error">Motif : {item.decision_note}</FormAlert>
      )}
      <div>
        <p className="text-sm font-medium">Justificatifs (privés, visibles de vous et de l’équipe de vérification)</p>
        <ul className="mt-1 flex flex-wrap gap-2">
          {item.documents.map((doc) => (
            <li key={doc.id}>
              <AttachmentLink path={`/verifications/${item.id}/documents/${doc.id}/`} name={doc.original_name} size={doc.size_bytes} />
            </li>
          ))}
          {item.documents.length === 0 && <li className="text-sm text-muted">Aucun document joint.</li>}
        </ul>
      </div>
      {canUpload && (
        <Field label="Ajouter un justificatif" hint="PDF, JPG, PNG ou WebP.">
          {({ inputId }) => (
          <input
            id={inputId}
            type="file"
            accept=".pdf,.jpg,.jpeg,.png,.webp"
            disabled={upload.isPending}
            onChange={(event) => {
              const file = event.target.files?.[0]
              if (file) upload.mutate(file)
              event.target.value = ''
            }}
          />
          )}
        </Field>
      )}
      {upload.isError && <FormAlert tone="error">{errorMessage(upload.error)}</FormAlert>}
      {item.status === 'INFO_REQUESTED' && (
        <form
          className="space-y-2"
          onSubmit={(event) => {
            event.preventDefault()
            respond.mutate()
          }}
        >
          <Field label="Votre réponse">
            {({ inputId }) => <TextArea id={inputId} rows={3} value={message} onChange={(e) => setMessage(e.target.value)} maxLength={1000} />}
          </Field>
          {respond.isError && <FormAlert tone="error">{errorMessage(respond.error)}</FormAlert>}
          <Button type="submit" disabled={respond.isPending}>Envoyer ma réponse</Button>
        </form>
      )}
    </Card>
  )
}

/** Suivi des demandes de vérification de l’utilisateur connecté (identité, activité). */
export function MyVerificationsPage() {
  const queryClient = useQueryClient()
  const [kind, setKind] = useState('IDENTITY')
  const [message, setMessage] = useState('')
  const list = useQuery({ queryKey: ['my-verifications'], queryFn: myVerificationsApi.list })
  const create = useMutation({
    mutationFn: () => myVerificationsApi.create(kind, message),
    onSuccess: () => {
      setMessage('')
      return queryClient.invalidateQueries({ queryKey: ['my-verifications'] })
    },
  })

  return (
    <div className="mx-auto w-full max-w-3xl space-y-5 px-4 py-6">
      <PageHeader
        title="Mes vérifications"
        subtitle="Un badge de vérification est attribué après examen de vos justificatifs. Ils ne sont jamais publics."
      />
      <Card className="space-y-3">
        <h2 className="flex items-center gap-2 font-semibold text-ink">
          <BadgeCheck aria-hidden="true" className="size-5 text-primary-700" />
          Demander une vérification
        </h2>
        <form
          className="space-y-3"
          onSubmit={(event) => {
            event.preventDefault()
            create.mutate()
          }}
        >
          <Field label="Type de vérification">
            {({ inputId }) => (
              <SelectInput id={inputId} value={kind} onChange={(e) => setKind(e.target.value)}>
                {KINDS.map((k) => (
                  <option key={k.value} value={k.value}>{k.label}</option>
                ))}
              </SelectInput>
            )}
          </Field>
          <Field label="Message pour l’équipe" optional>
            {({ inputId }) => <TextArea id={inputId} rows={2} value={message} onChange={(e) => setMessage(e.target.value)} maxLength={1000} />}
          </Field>
          {create.isError && <FormAlert tone="error">{errorMessage(create.error)}</FormAlert>}
          <Button type="submit" disabled={create.isPending}>Envoyer la demande</Button>
        </form>
        <p className="text-xs text-muted">
          La vérification d’une organisation ou d’une qualification se demande depuis « Mon organisation » et le profil professionnel.
        </p>
      </Card>
      {list.isPending && <LoadingState />}
      {list.isError && <ErrorState onRetry={() => list.refetch()} />}
      {list.data?.length === 0 && <EmptyState icon={BadgeCheck} title="Aucune demande">Vos demandes de vérification apparaîtront ici.</EmptyState>}
      {list.data?.map((item) => <VerificationCard key={item.id} item={item} />)}
    </div>
  )
}
