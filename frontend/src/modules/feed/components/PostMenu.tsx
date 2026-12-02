import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef } from 'react'
import { ReportButton } from '../../../components/common/ReportButton'
import { Button } from '../../../components/ui/Button'
import { FormAlert } from '../../../components/ui/Form'
import { errorMessage } from '../../../utils/errors'
import type { FeedPost } from '../../../types/phase10'
import { feedApi } from '../api'
import { useAuth } from '../../auth/useAuth'
import { ButtonLink } from '../../../components/ui/Button'
import { paths } from '../../../routes/paths'

/** Menu « Plus » : signaler (pour les autres) ou supprimer (pour l'auteur). */
export function PostMenu({ post, open, onClose }: { post: FeedPost; open: boolean; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null)
  const queryClient = useQueryClient()
  const { status } = useAuth()
  const remove = useMutation({
    mutationFn: () => feedApi.remove(post.id),
    onSuccess: () => {
      onClose()
      void queryClient.invalidateQueries({ queryKey: ['feed'] })
    },
  })

  useEffect(() => {
    const dialog = ref.current
    if (!dialog) return
    if (open && !dialog.open) {
      if (typeof dialog.showModal === 'function') dialog.showModal()
      else dialog.setAttribute('open', '')
    }
    if (!open && dialog.open) dialog.close()
  }, [open])

  if (!open) return null
  return (
    <dialog
      ref={ref}
      aria-label="Plus d’options"
      onCancel={(event) => {
        event.preventDefault()
        onClose()
      }}
      className="m-auto w-[calc(100%-2rem)] max-w-md rounded-3xl border border-line bg-white p-6 shadow-xl backdrop:bg-ink/60"
    >
      <h2 className="text-xl font-bold text-primary-900">{post.title}</h2>
      <div className="mt-4 space-y-3 text-lg">
        {post.is_mine ? (
          <>
            <p className="text-muted">Cette réalisation est la vôtre.</p>
            {remove.isError && <FormAlert tone="error">{errorMessage(remove.error)}</FormAlert>}
            <Button variant="secondary" className="w-full text-danger" disabled={remove.isPending} onClick={() => remove.mutate()}>
              Supprimer cette publication
            </Button>
          </>
        ) : status !== 'authenticated' ? (
          <ButtonLink to={paths.login} variant="secondary" className="w-full">
            Se connecter pour signaler
          </ButtonLink>
        ) : (
          <ReportButton targetType="portfolio_item" targetId={post.id} />
        )}
      </div>
      <Button className="mt-5 w-full" onClick={onClose}>
        Fermer
      </Button>
    </dialog>
  )
}
