import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Send, X } from 'lucide-react'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { ButtonLink } from '../../../components/ui/Button'
import { FormAlert } from '../../../components/ui/Form'
import { paths } from '../../../routes/paths'
import { apiClient } from '../../../services/api'
import type { FeedPost, PostComment } from '../../../types/phase10'
import { errorMessage } from '../../../utils/errors'
import { formatRelative } from '../../services/labels'
import { useAuth } from '../../auth/useAuth'
import { feedApi, patchPost } from '../api'

function CommentRow({ comment, canReport, onDelete }: { comment: PostComment; canReport: boolean; onDelete: () => void }) {
  const report = useMutation({
    mutationFn: () => apiClient.post('/reports/', { target_type: 'post_comment', target_id: comment.id, category: 'INAPPROPRIATE' }),
  })
  return (
    <li className="space-y-0.5">
      <p className="text-sm font-semibold text-muted">
        {comment.author_name}
        {comment.is_author && <span className="ml-2 rounded bg-accent-100 px-1.5 text-xs text-ink">Artisan</span>}
        <span className="ml-2 font-normal">{formatRelative(comment.created_at)}</span>
      </p>
      <p className="text-base break-words whitespace-pre-line text-ink">{comment.body}</p>
      <div className="flex gap-4 text-sm font-semibold text-muted">
        {comment.can_delete && (
          <button type="button" onClick={onDelete} className="min-h-10 underline">
            Supprimer
          </button>
        )}
        {canReport && !comment.can_delete && (
          <button type="button" disabled={report.isPending || report.isSuccess} onClick={() => report.mutate()} className="min-h-10 underline">
            {report.isSuccess ? 'Signalé' : 'Signaler'}
          </button>
        )}
        {report.isError && <span role="alert">{errorMessage(report.error)}</span>}
      </div>
    </li>
  )
}

/** Panneau des commentaires qui monte du bas de l'écran. */
export function CommentsSheet({ post, onClose }: { post: FeedPost; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null)
  const queryClient = useQueryClient()
  const { status } = useAuth()
  const connected = status === 'authenticated'
  const [body, setBody] = useState('')
  const comments = useQuery({ queryKey: ['feed', 'comments', post.id], queryFn: () => feedApi.comments(post.id) })

  const refresh = async () => {
    await queryClient.invalidateQueries({ queryKey: ['feed', 'comments', post.id] })
    patchPost(queryClient, await feedApi.get(post.id))
  }
  const send = useMutation({
    mutationFn: () => feedApi.addComment(post.id, body.trim()),
    onSuccess: () => {
      setBody('')
      void refresh()
    },
  })
  const remove = useMutation({ mutationFn: (id: string) => feedApi.removeComment(id), onSuccess: () => void refresh() })

  useEffect(() => {
    const dialog = ref.current
    if (!dialog || dialog.open) return
    if (typeof dialog.showModal === 'function') dialog.showModal()
    else dialog.setAttribute('open', '')
  }, [])

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (body.trim()) send.mutate()
  }

  return (
    <dialog
      ref={ref}
      aria-label="Commentaires"
      onCancel={(event) => {
        event.preventDefault()
        onClose()
      }}
      className="mx-auto mt-auto mb-0 h-[70dvh] max-h-[70dvh] w-full max-w-lg rounded-t-3xl bg-white p-0 backdrop:bg-black/50"
    >
      <div className="flex h-full flex-col">
        <header className="flex items-center justify-between border-b border-line px-4 py-2">
          <h2 className="text-lg font-bold text-primary-900">Commentaires ({post.comments_count})</h2>
          <button type="button" onClick={onClose} aria-label="Fermer les commentaires" className="flex size-12 items-center justify-center">
            <X aria-hidden="true" />
          </button>
        </header>
        <div className="min-h-0 flex-1 overflow-y-auto px-4 py-3">
          {comments.isPending && <LoadingState />}
          {comments.isError && <ErrorState error={comments.error} onRetry={() => comments.refetch()} />}
          {comments.data?.results.length === 0 && <p className="py-8 text-center text-muted">Aucun commentaire. Écrivez le premier !</p>}
          <ul className="space-y-4">
            {comments.data?.results.map((comment) => (
              <CommentRow key={comment.id} comment={comment} canReport={connected} onDelete={() => remove.mutate(comment.id)} />
            ))}
          </ul>
        </div>
        <footer className="border-t border-line p-3">
          {(send.isError || remove.isError) && <FormAlert tone="error">{errorMessage(send.error ?? remove.error)}</FormAlert>}
          {connected ? (
            <form onSubmit={submit} className="flex gap-2">
              <input
                value={body}
                onChange={(event) => setBody(event.target.value)}
                maxLength={500}
                aria-label="Votre commentaire"
                placeholder="Ajouter un commentaire…"
                className="min-h-12 min-w-0 flex-1 rounded-full border border-line px-4 text-base"
              />
              <button
                type="submit"
                aria-label="Envoyer le commentaire"
                disabled={send.isPending || !body.trim()}
                className="flex size-12 shrink-0 items-center justify-center rounded-full bg-primary-700 text-white disabled:opacity-50"
              >
                <Send aria-hidden="true" className="size-5" />
              </button>
            </form>
          ) : (
            <ButtonLink to={paths.login} className="w-full">
              Se connecter pour commenter
            </ButtonLink>
          )}
        </footer>
      </div>
    </dialog>
  )
}
