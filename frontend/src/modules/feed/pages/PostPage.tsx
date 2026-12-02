import { useQuery } from '@tanstack/react-query'
import { ArrowLeft } from 'lucide-react'
import { useNavigate, useParams, useSearchParams } from 'react-router'
import { ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { ButtonLink } from '../../../components/ui/Button'
import { paths } from '../../../routes/paths'
import { feedApi } from '../api'
import { FeedViewer } from '../components/FeedViewer'

/**
 * Une réalisation en plein écran (lien partagé). Ouverte depuis la grille d'un artisan (`?artiste=`),
 * on peut faire défiler toutes ses autres réalisations.
 */
export function PostPage() {
  const { id = '' } = useParams()
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const author = params.get('artiste') ?? ''
  const type = params.get('type') ?? ''

  const post = useQuery({ queryKey: ['feed', 'post', id], queryFn: () => feedApi.get(id) })
  const others = useQuery({
    queryKey: ['feed', 'page', 'artist', author, type],
    queryFn: () => feedApi.list({ author, type }, 1),
    enabled: Boolean(author),
  })

  const list = others.data?.results ?? []
  const index = list.findIndex((item) => item.id === id)
  const ready = post.isSuccess && (!author || !others.isPending)
  const posts = post.data ? (index >= 0 ? list : [post.data]) : []

  return (
    <div className="relative mx-auto h-full max-w-lg bg-black">
      <h1 className="sr-only">Une réalisation</h1>
      <button
        type="button"
        aria-label="Retour"
        onClick={() => (window.history.length > 1 ? navigate(-1) : navigate(paths.home))}
        className="absolute top-2 left-2 z-20 flex size-12 items-center justify-center rounded-full bg-black/50 text-white"
      >
        <ArrowLeft aria-hidden="true" />
      </button>
      {!ready && !post.isError && <LoadingState />}
      {post.isError && (
        <div className="space-y-4 p-4 pt-20">
          <ErrorState error={post.error} onRetry={() => post.refetch()} />
          <ButtonLink to={paths.home} variant="secondary">
            Voir les autres réalisations
          </ButtonLink>
        </div>
      )}
      {ready && <FeedViewer posts={posts} startIndex={Math.max(index, 0)} />}
    </div>
  )
}
