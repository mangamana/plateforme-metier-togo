import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Bookmark, Clapperboard, Heart, Play } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'
import { ConfirmDialog } from '../../../components/common/ConfirmDialog'
import { EmptyState, ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Pagination } from '../../../components/common/Pagination'
import { Badge } from '../../../components/ui/Badge'
import { ButtonLink } from '../../../components/ui/Button'
import { Container } from '../../../components/ui/Container'
import { paths } from '../../../routes/paths'
import type { FeedPost } from '../../../types/phase10'
import { feedApi } from '../api'

const STATUS = {
  PUBLISHED: { label: 'Visible dans le fil', tone: 'success' },
  PRIVATE: { label: 'Privée', tone: 'neutral' },
  SUSPENDED: { label: 'Masquée par l’équipe', tone: 'danger' },
} as const

function Thumb({ post }: { post: FeedPost }) {
  const first = post.media[0]
  const isVideo = first?.media_type === 'VIDEO'
  const src = first?.thumbnail_url ?? (isVideo ? null : first?.url)
  return (
    <span className="relative flex size-24 shrink-0 items-center justify-center overflow-hidden rounded-2xl bg-sand-200 text-muted">
      {src ? <img src={src} alt="" className="size-full object-cover" loading="lazy" /> : <Clapperboard aria-hidden="true" className="size-8" />}
      {isVideo && <Play aria-hidden="true" className="absolute size-8 rounded-full bg-ink/60 p-1.5 text-white" />}
    </span>
  )
}

function PostRow({ post, mine, onDelete }: { post: FeedPost; mine: boolean; onDelete?: (post: FeedPost) => void }) {
  const status = STATUS[post.status]
  return (
    <li className="flex gap-4 rounded-3xl border-2 border-line bg-white p-3">
      <Thumb post={post} />
      <div className="min-w-0 flex-1 space-y-1.5">
        <Link to={`/publications/${post.id}`} className="block truncate text-lg font-bold text-primary-900 hover:underline">
          {post.title}
        </Link>
        <p className="truncate text-base text-muted">{mine ? '' : `${post.author.name} · `}{post.profession?.name}</p>
        <p className="flex items-center gap-4 text-base text-muted">
          <span className="inline-flex items-center gap-1"><Heart aria-hidden="true" className="size-4" /> {post.likes_count}</span>
          <span className="inline-flex items-center gap-1"><Bookmark aria-hidden="true" className="size-4" /> {post.saves_count}</span>
        </p>
        {mine && (
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={status.tone}>{status.label}</Badge>
            <button type="button" onClick={() => onDelete?.(post)} className="min-h-12 px-2 text-base font-semibold text-danger underline">
              Supprimer
            </button>
          </div>
        )}
      </div>
    </li>
  )
}

/** « Mes publications » : ce que j'ai publié dans le fil, avec l'état de chaque publication. */
export function MyPostsPage() {
  const [page, setPage] = useState(1)
  const [toDelete, setToDelete] = useState<FeedPost | null>(null)
  const queryClient = useQueryClient()
  const posts = useQuery({ queryKey: ['feed', 'page', 'mine', page], queryFn: () => feedApi.mine(page) })
  const remove = useMutation({
    mutationFn: (id: string) => feedApi.remove(id),
    onSuccess: () => {
      setToDelete(null)
      void queryClient.invalidateQueries({ queryKey: ['feed'] })
    },
  })

  return (
    <Container className="max-w-3xl space-y-6 py-8">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h1 className="text-3xl font-bold text-primary-900">Mes publications</h1>
        <ButtonLink to={paths.publish}>Publier une réalisation</ButtonLink>
      </div>
      {posts.isPending && <LoadingState />}
      {posts.isError && <ErrorState error={posts.error} onRetry={() => posts.refetch()} />}
      {posts.isSuccess && posts.data.count === 0 && (
        <EmptyState icon={Clapperboard} title="Vous n’avez rien publié" action={<ButtonLink to={paths.publish}>Publier ma première réalisation</ButtonLink>}>
          Montrez votre travail : les clients le verront dans le fil.
        </EmptyState>
      )}
      {posts.isSuccess && posts.data.count > 0 && (
        <>
          <ul className="space-y-3">
            {posts.data.results.map((post) => (
              <PostRow key={post.id} post={post} mine onDelete={setToDelete} />
            ))}
          </ul>
          <Pagination page={page} count={posts.data.count} onChange={setPage} pageSize={10} />
        </>
      )}
      <ConfirmDialog
        open={toDelete !== null}
        title="Supprimer cette publication ?"
        confirmLabel="Supprimer"
        danger
        busy={remove.isPending}
        onConfirm={() => toDelete && remove.mutate(toDelete.id)}
        onCancel={() => setToDelete(null)}
      >
        <p>La photo ou la vidéo sera effacée. Cette action ne peut pas être annulée.</p>
      </ConfirmDialog>
    </Container>
  )
}

/** « Mes réalisations gardées » : les publications que j'ai enregistrées pour les retrouver. */
export function SavedPostsPage() {
  const [page, setPage] = useState(1)
  const posts = useQuery({ queryKey: ['feed', 'page', 'saved', page], queryFn: () => feedApi.saved(page) })
  return (
    <Container className="max-w-3xl space-y-6 py-8">
      <h1 className="text-3xl font-bold text-primary-900">Réalisations gardées</h1>
      {posts.isPending && <LoadingState />}
      {posts.isError && <ErrorState error={posts.error} onRetry={() => posts.refetch()} />}
      {posts.isSuccess && posts.data.count === 0 && (
        <EmptyState icon={Bookmark} title="Rien de gardé pour l’instant" action={<ButtonLink to={paths.home}>Voir les réalisations</ButtonLink>}>
          Appuyez sur « Garder » sous une réalisation pour la retrouver ici.
        </EmptyState>
      )}
      {posts.isSuccess && posts.data.count > 0 && (
        <>
          <ul className="space-y-3">
            {posts.data.results.map((post) => (
              <PostRow key={post.id} post={post} mine={false} />
            ))}
          </ul>
          <Pagination page={page} count={posts.data.count} onChange={setPage} pageSize={10} />
        </>
      )}
    </Container>
  )
}
