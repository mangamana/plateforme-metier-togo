import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Ban, CheckCheck, Check, Flag, Paperclip, Send, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router'
import { AttachmentLink } from '../../../components/common/AuthFile'
import { ConfirmDialog } from '../../../components/common/ConfirmDialog'
import { ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { errorMessage } from '../../../utils/errors'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Container } from '../../../components/ui/Container'
import { Field, FormAlert, SelectInput, TextArea } from '../../../components/ui/Form'
import { paths } from '../../../routes/paths'
import type { ChatMessage } from '../../../types/services'
import { cn } from '../../../utils/cn'
import { VoiceRecorder } from '../../assistant/VoiceRecorder'
import { REPORT_REASONS, formatDateTime, formatFileSize } from '../../services/labels'
import { links } from '../../services/links'
import { POLL_MS, messagingApi } from '../api'

const PAGE = 50
const MAX_FILES = 3
const MAX_BODY = 4000

export function ConversationPage() {
  const { id = '' } = useParams()
  const queryClient = useQueryClient()
  const [limit, setLimit] = useState(PAGE)
  const [body, setBody] = useState('')
  const [files, setFiles] = useState<File[]>([])
  const [dialog, setDialog] = useState<'block' | 'unblock' | 'report' | null>(null)
  const [reason, setReason] = useState('HARASSMENT')
  const [details, setDetails] = useState('')
  const [notice, setNotice] = useState<string | null>(null)
  const fileInput = useRef<HTMLInputElement>(null)
  const bottom = useRef<HTMLDivElement>(null)

  const conversation = useQuery({ queryKey: ['conversation', id], queryFn: () => messagingApi.conversation(id) })
  // Pas de WebSocket : les nouveaux messages sont récupérés par interrogation régulière.
  const messages = useQuery({
    queryKey: ['messages', id, limit],
    queryFn: () => messagingApi.messages(id, { limit }),
    refetchInterval: POLL_MS,
    refetchIntervalInBackground: false,
  })

  const invalidateCounters = () => {
    void queryClient.invalidateQueries({ queryKey: ['unread'] })
    void queryClient.invalidateQueries({ queryKey: ['conversations'] })
  }

  const unreadFromOther = (messages.data?.results ?? []).some((message) => !message.is_mine)
  const lastId = messages.data?.results.at(-1)?.id
  const markRead = useMutation({ mutationFn: () => messagingApi.markRead(id), onSuccess: invalidateCounters })
  const { mutate: markAsRead } = markRead
  useEffect(() => {
    if (lastId && unreadFromOther) markAsRead()
  }, [lastId, unreadFromOther, markAsRead])

  useEffect(() => {
    bottom.current?.scrollIntoView?.({ block: 'end' })
  }, [lastId])

  const send = useMutation({
    mutationFn: () => messagingApi.send(id, body.trim(), files),
    onSuccess: async () => {
      setBody('')
      setFiles([])
      await queryClient.invalidateQueries({ queryKey: ['messages', id] })
      invalidateCounters()
    },
  })

  const sendVoice = useMutation({
    mutationFn: ({ audio, filename }: { audio: Blob; filename: string }) => messagingApi.sendAudio(id, audio, filename),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['messages', id] })
      invalidateCounters()
    },
  })

  const moderate = useMutation({
    mutationFn: async (action: 'block' | 'unblock' | 'report') => {
      const other = conversation.data?.other.id as string
      if (action === 'block') await messagingApi.block(other)
      if (action === 'unblock') await messagingApi.unblock(other)
      if (action === 'report') await messagingApi.report(id, { reason, details })
      return action
    },
    onSuccess: async (action) => {
      setDialog(null)
      setNotice(
        { block: 'Utilisateur bloqué : plus aucun message ne peut être échangé.', unblock: 'Utilisateur débloqué.', report: 'Merci, votre signalement sera examiné par l’administration.' }[action],
      )
      await queryClient.invalidateQueries({ queryKey: ['conversation', id] })
    },
  })

  if (conversation.isPending) return <LoadingState label="Chargement de la conversation…" />
  if (conversation.isError) {
    return (
      <Container className="max-w-3xl py-8">
        <ErrorState error={conversation.error} onRetry={() => conversation.refetch()} />
        <ButtonLink to={paths.conversations} variant="ghost" className="mt-4">
          Retour aux messages
        </ButtonLink>
      </Container>
    )
  }

  const info = conversation.data
  const canSend = info.can_send !== false
  const tooLong = body.length > MAX_BODY
  const canSubmit = (body.trim().length > 0 || files.length > 0) && !tooLong && !send.isPending
  const requestLink =
    info.request.kind === 'listing'
      ? `/marketplace/${info.request.id}`
      : info.request.kind === 'job_application'
      ? info.request.is_mine
        ? paths.candidateApplications
        : paths.recruiterOfferApplications.replace(':id', info.request.opportunity_id ?? '')
      : info.request.is_mine
        ? links.requestDetail(info.request.id)
        : links.availableRequest(info.request.id)

  return (
    <Container className="flex max-w-3xl flex-col gap-4 py-6">
      <header className="flex flex-wrap items-center justify-between gap-2">
        <div className="min-w-0">
          <ButtonLink to={paths.conversations} variant="ghost" className="-ml-3">
            ← Messages
          </ButtonLink>
          <h1 className="truncate text-xl font-bold text-primary-900">{info.other.name}</h1>
          <p className="truncate text-sm text-muted">
            À propos de{' '}
            <Link to={requestLink} className="font-medium text-primary-800 hover:underline">
              {info.request.title}
            </Link>
            {info.other.slug && (
              <>
                {' · '}
                <Link to={links.publicProfile(info.other.slug)} className="hover:underline">
                  Voir le profil
                </Link>
              </>
            )}
          </p>
        </div>
        <div className="flex gap-1">
          <Button variant="ghost" onClick={() => setDialog('report')} aria-label="Signaler cet utilisateur">
            <Flag aria-hidden="true" className="size-4" />
          </Button>
          <Button
            variant="ghost"
            onClick={() => setDialog(info.blocked_by_me ? 'unblock' : 'block')}
            aria-label={info.blocked_by_me ? 'Débloquer cet utilisateur' : 'Bloquer cet utilisateur'}
          >
            <Ban aria-hidden="true" className="size-4" />
          </Button>
        </div>
      </header>

      {notice && <FormAlert tone="success">{notice}</FormAlert>}
      {moderate.error && <FormAlert tone="error">{errorMessage(moderate.error)}</FormAlert>}

      <section
        aria-label="Messages"
        aria-live="polite"
        className="min-h-[40vh] space-y-3 rounded-2xl border border-line bg-white p-4"
      >
        {messages.isPending && <LoadingState label="Chargement des messages…" />}
        {messages.isError && <ErrorState error={messages.error} onRetry={() => messages.refetch()} />}
        {messages.data?.has_more && (
          <div className="text-center">
            <Button variant="ghost" onClick={() => setLimit(limit + PAGE)}>
              Afficher les messages précédents
            </Button>
          </div>
        )}
        {messages.data && messages.data.results.length === 0 && (
          <p className="py-10 text-center text-sm text-muted">Aucun message. Écrivez le premier !</p>
        )}
        {messages.data?.results.map((message) => <Bubble key={message.id} message={message} />)}
        <div ref={bottom} />
      </section>

      {canSend ? (
        <form
          className="space-y-2"
          onSubmit={(event) => {
            event.preventDefault()
            if (canSubmit) send.mutate()
          }}
        >
          {files.length > 0 && (
            <ul className="flex flex-wrap gap-2">
              {files.map((file, index) => (
                <li key={`${file.name}-${index}`} className="flex items-center gap-1 rounded-full bg-sand-100 py-1 pl-3 pr-1 text-xs">
                  {file.name} ({formatFileSize(file.size)})
                  <button type="button" aria-label={`Retirer ${file.name}`} className="flex size-7 items-center justify-center" onClick={() => setFiles(files.filter((_, i) => i !== index))}>
                    <X aria-hidden="true" className="size-3.5" />
                  </button>
                </li>
              ))}
            </ul>
          )}
          <div className="flex items-end gap-2">
            <input
              ref={fileInput}
              type="file"
              multiple
              accept="image/jpeg,image/png,image/webp,application/pdf"
              className="sr-only"
              aria-label="Joindre des fichiers"
              onChange={(event) => {
                setFiles([...files, ...Array.from(event.target.files ?? [])].slice(0, MAX_FILES))
                event.target.value = ''
              }}
            />
            <Button variant="secondary" aria-label="Joindre un fichier" disabled={files.length >= MAX_FILES} onClick={() => fileInput.current?.click()}>
              <Paperclip aria-hidden="true" className="size-4" />
            </Button>
            <VoiceRecorder
              label="Message vocal"
              disabled={sendVoice.isPending}
              onRecorded={(audio, filename) => sendVoice.mutate({ audio, filename })}
            />
            <TextArea
              aria-label="Votre message"
              rows={2}
              className="min-h-11 flex-1"
              placeholder="Écrire un message…"
              value={body}
              aria-invalid={tooLong}
              onChange={(event) => setBody(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === 'Enter' && (event.ctrlKey || event.metaKey) && canSubmit) send.mutate()
              }}
            />
            <Button type="submit" disabled={!canSubmit} aria-label="Envoyer le message">
              <Send aria-hidden="true" className="size-4" />
            </Button>
          </div>
          {tooLong && <p className="text-sm text-danger">Message trop long ({MAX_BODY} caractères maximum).</p>}
          {send.isError && <FormAlert tone="error">{errorMessage(send.error, 'Envoi impossible.')}</FormAlert>}
        </form>
      ) : (
        <FormAlert tone="info">Vous ne pouvez plus écrire dans cette conversation (utilisateur bloqué ou demande close).</FormAlert>
      )}

      <ConfirmDialog
        open={dialog === 'block'}
        title="Bloquer cet utilisateur ?"
        confirmLabel="Bloquer"
        danger
        busy={moderate.isPending}
        onCancel={() => setDialog(null)}
        onConfirm={() => moderate.mutate('block')}
      >
        <p>Vous ne pourrez plus vous écrire ni l’un ni l’autre. Vous pouvez le débloquer à tout moment.</p>
      </ConfirmDialog>
      <ConfirmDialog
        open={dialog === 'unblock'}
        title="Débloquer cet utilisateur ?"
        confirmLabel="Débloquer"
        busy={moderate.isPending}
        onCancel={() => setDialog(null)}
        onConfirm={() => moderate.mutate('unblock')}
      />
      <ConfirmDialog
        open={dialog === 'report'}
        title="Signaler cet utilisateur"
        confirmLabel="Envoyer le signalement"
        busy={moderate.isPending}
        onCancel={() => setDialog(null)}
        onConfirm={() => moderate.mutate('report')}
      >
        <Field label="Motif">
          {({ inputId }) => (
            <SelectInput id={inputId} value={reason} onChange={(event) => setReason(event.target.value)}>
              {REPORT_REASONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </SelectInput>
          )}
        </Field>
        <Field label="Précisions" optional>
          {({ inputId }) => <TextArea id={inputId} rows={3} maxLength={1000} value={details} onChange={(event) => setDetails(event.target.value)} />}
        </Field>
        <p>L’administration ne lit la conversation que dans le cadre du traitement de ce signalement.</p>
      </ConfirmDialog>
    </Container>
  )
}

function Bubble({ message }: { message: ChatMessage }) {
  return (
    <div className={cn('flex', message.is_mine ? 'justify-end' : 'justify-start')}>
      <div
        className={cn(
          'max-w-[85%] space-y-2 rounded-2xl px-4 py-2 text-sm',
          message.is_mine ? 'rounded-br-md bg-primary-700 text-white' : 'rounded-bl-md bg-sand-100 text-ink',
        )}
      >
        {message.body && <p className="whitespace-pre-wrap break-words">{message.body}</p>}
        {message.attachments.map((attachment) => (
          <div key={attachment.id}>
            <AttachmentLink path={attachment.download_path} name={attachment.original_name} size={attachment.size_bytes} kind={attachment.kind} />
          </div>
        ))}
        <p className={cn('flex items-center justify-end gap-1 text-[11px]', message.is_mine ? 'text-primary-100' : 'text-muted')}>
          <time dateTime={message.created_at}>{formatDateTime(message.created_at)}</time>
          {message.is_mine &&
            (message.is_read ? (
              <CheckCheck aria-label="Lu" className="size-3.5" />
            ) : (
              <Check aria-label="Envoyé" className="size-3.5" />
            ))}
        </p>
      </div>
    </div>
  )
}
