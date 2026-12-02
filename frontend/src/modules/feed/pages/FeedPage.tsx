import { useInfiniteQuery } from '@tanstack/react-query'
import { Clapperboard, Search, X } from 'lucide-react'
import { useCallback, useState, type FormEvent } from 'react'
import { useSearchParams } from 'react-router'
import { ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { paths } from '../../../routes/paths'
import { cn } from '../../../utils/cn'
import { useRequireLogin } from '../useRequireLogin'
import { useCategories } from '../../referentials/api'
import { feedApi } from '../api'
import { FeedViewer } from '../components/FeedViewer'

function TopTab({ active, onClick, children }: { active: boolean; onClick: () => void; children: string }) {
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={onClick}
      className={cn(
        'min-h-12 border-b-4 px-2 text-lg font-bold drop-shadow-[0_1px_3px_rgba(0,0,0,0.9)]',
        active ? 'border-white text-white' : 'border-transparent text-white/70',
      )}
    >
      {children}
    </button>
  )
}

/** Panneau de recherche : un mot (nom, métier, travail) ou une catégorie de métiers. */
function SearchPanel({ text, category, onApply, onClose }: { text: string; category: string; onApply: (q: string, category: string) => void; onClose: () => void }) {
  const categories = useCategories()
  const [value, setValue] = useState(text)
  const submit = (event: FormEvent) => {
    event.preventDefault()
    onApply(value.trim(), category)
  }
  return (
    <div role="dialog" aria-label="Rechercher" className="absolute inset-0 z-30 overflow-y-auto bg-white p-4">
      <form onSubmit={submit} className="flex gap-2">
        <input
          autoFocus
          value={value}
          onChange={(event) => setValue(event.target.value)}
          aria-label="Chercher un artisan ou un travail"
          placeholder="Couturier, robe, maçon…"
          className="min-h-12 min-w-0 flex-1 rounded-full border border-line px-4 text-base"
        />
        <Button type="submit">Chercher</Button>
        <button type="button" onClick={onClose} aria-label="Fermer la recherche" className="flex size-12 shrink-0 items-center justify-center">
          <X aria-hidden="true" />
        </button>
      </form>
      <h2 className="mt-6 text-lg font-bold text-primary-900">Choisir un métier</h2>
      <div className="mt-3 flex flex-wrap gap-2">
        {[{ id: '', name: 'Tout voir' }, ...(categories.data ?? [])].map((item) => (
          <button
            key={item.id}
            type="button"
            aria-pressed={category === String(item.id)}
            onClick={() => onApply(value.trim(), String(item.id))}
            className={cn(
              'min-h-12 rounded-full border-2 px-5 text-base font-semibold',
              category === String(item.id) ? 'border-primary-700 bg-primary-700 text-white' : 'border-line bg-white text-ink',
            )}
          >
            {item.name}
          </button>
        ))}
      </div>
    </div>
  )
}

/** Accueil : le fil des réalisations. On fait glisser vers le haut pour voir la suivante. */
export function FeedPage() {
  const [params, setParams] = useSearchParams()
  const requireLogin = useRequireLogin()
  const following = params.get('abonnements') === '1'
  const category = params.get('metier') ?? ''
  const q = params.get('q') ?? ''
  const [searching, setSearching] = useState(false)

  const filters = { category, q, following: following ? '1' : '' }
  const query = useInfiniteQuery({
    queryKey: ['feed', 'list', filters],
    initialPageParam: 1,
    queryFn: ({ pageParam }) => feedApi.list(filters, pageParam),
    getNextPageParam: (last, pages) => (last.next ? pages.length + 1 : undefined),
  })
  const posts = query.data?.pages.flatMap((page) => page.results) ?? []
  const { hasNextPage, isFetchingNextPage, fetchNextPage } = query
  const loadMore = useCallback(() => {
    if (hasNextPage && !isFetchingNextPage) void fetchNextPage()
  }, [hasNextPage, isFetchingNextPage, fetchNextPage])

  const apply = (values: Record<string, string>) => {
    const next = new URLSearchParams()
    for (const [key, value] of Object.entries(values)) if (value) next.set(key, value)
    setParams(next, { replace: true })
  }

  return (
    <div className="relative mx-auto h-full max-w-lg bg-black">
      <h1 className="sr-only">Les réalisations des artisans</h1>
      <div className="absolute inset-x-0 top-0 z-20 flex items-center justify-center gap-4 pt-[env(safe-area-inset-top)]">
        <TopTab active={following} onClick={() => requireLogin(() => apply({ abonnements: '1' }))}>
          Abonnements
        </TopTab>
        <TopTab active={!following} onClick={() => apply({})}>
          Pour toi
        </TopTab>
        <button
          type="button"
          onClick={() => setSearching(true)}
          aria-label="Rechercher"
          className="absolute right-3 flex size-12 items-center justify-center text-white drop-shadow-[0_1px_3px_rgba(0,0,0,0.9)]"
        >
          <Search aria-hidden="true" className="size-7" />
        </button>
      </div>

      <div key={`${category}|${q}|${following}`} className="size-full">
        {query.isPending && (
          <div className="flex h-full items-center justify-center text-white [&_*]:text-white">
            <LoadingState label="Chargement des réalisations…" />
          </div>
        )}
        {query.isError && (
          <div className="p-4 pt-24">
            <ErrorState error={query.error} onRetry={() => query.refetch()} />
          </div>
        )}
        {query.isSuccess && posts.length === 0 && (
          <div className="flex h-full flex-col items-center justify-center gap-4 bg-sand-50 p-8 text-center">
            <Clapperboard aria-hidden="true" className="size-14 text-primary-700" />
            <p className="text-2xl font-bold text-primary-900">
              {following ? 'Vous ne suivez encore personne' : 'Aucune réalisation pour le moment'}
            </p>
            {following || q || category ? (
              <Button size="lg" onClick={() => apply({})}>
                Voir toutes les réalisations
              </Button>
            ) : (
              <ButtonLink to={paths.publish} size="lg">
                Publier ma réalisation
              </ButtonLink>
            )}
            <ButtonLink to={paths.services} variant="secondary" size="lg">
              Voir tous les services
            </ButtonLink>
          </div>
        )}
        {posts.length > 0 && <FeedViewer posts={posts} loadingMore={isFetchingNextPage} onNearEnd={loadMore} />}
      </div>

      {searching && (
        <SearchPanel
          text={q}
          category={category}
          onClose={() => setSearching(false)}
          onApply={(text, nextCategory) => {
            apply({ q: text, metier: nextCategory })
            setSearching(false)
          }}
        />
      )}
    </div>
  )
}
