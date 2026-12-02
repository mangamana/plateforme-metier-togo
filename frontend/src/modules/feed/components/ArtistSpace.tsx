import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Briefcase, Clapperboard, Heart, MessageCircle, Play } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { Link } from 'react-router'
import { LoadingState } from '../../../components/common/EmptyState'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { FormAlert } from '../../../components/ui/Form'
import { paths } from '../../../routes/paths'
import type { Artist, FeedPost } from '../../../types/phase10'
import { cn } from '../../../utils/cn'
import { errorMessage } from '../../../utils/errors'
import { feedApi, patchArtist } from '../api'
import { useRequireLogin } from '../useRequireLogin'
import { whatsappLink } from '../whatsapp'

const TABS = [
  { key: '', label: 'Tout' },
  { key: 'video', label: 'Vidéos' },
  { key: 'photo', label: 'Photos' },
  { key: 'info', label: 'Infos et avis' },
] as const

type Tab = (typeof TABS)[number]['key']

function Stat({ value, label }: { value: number; label: string }) {
  return (
    <div className="min-w-20 text-center">
      <dd className="text-xl font-bold text-ink">{value}</dd>
      <dt className="text-sm text-muted">{label}</dt>
    </div>
  )
}

function Actions({ artist }: { artist: Artist }) {
  const queryClient = useQueryClient()
  const requireLogin = useRequireLogin()
  const follow = useMutation({
    mutationFn: (on: boolean) => feedApi.follow(artist.slug, on),
    onSuccess: (updated) => patchArtist(queryClient, updated),
  })

  if (artist.is_me) {
    return (
      <div className="w-full max-w-md space-y-2">
        <div className="grid grid-cols-2 gap-2">
          <ButtonLink to={paths.professionalProfile} variant="secondary">
            Modifier le profil
          </ButtonLink>
          <ButtonLink to={paths.publish}>Publier</ButtonLink>
        </div>
        <ButtonLink to={paths.jobs} variant="accent" className="w-full">
          <Briefcase aria-hidden="true" className="size-5" />
          Postuler à un emploi
        </ButtonLink>
        <div className="flex flex-wrap justify-center gap-x-4 text-base font-semibold text-primary-800">
          <Link to={paths.candidateApplications} className="min-h-12 py-3 underline">
            Mes candidatures
          </Link>
          <Link to={paths.myPosts} className="min-h-12 py-3 underline">
            Mes publications
          </Link>
          <Link to={paths.dashboard} className="min-h-12 py-3 underline">
            Mon espace
          </Link>
        </div>
        {!artist.whatsapp && (
          <FormAlert tone="info">Ajoutez votre numéro WhatsApp dans « Modifier le profil » pour que les clients vous écrivent.</FormAlert>
        )}
      </div>
    )
  }

  return (
    <div className="w-full max-w-md space-y-2">
      <div className="flex gap-2">
        <Button
          className="flex-1"
          variant={artist.is_followed ? 'secondary' : 'primary'}
          aria-pressed={artist.is_followed}
          disabled={follow.isPending}
          onClick={() => requireLogin(() => follow.mutate(!artist.is_followed))}
        >
          {artist.is_followed ? 'Abonné' : 'Suivre'}
        </Button>
        {artist.whatsapp && (
          <a
            href={whatsappLink(artist.whatsapp)}
            rel="noreferrer"
            className="inline-flex min-h-12 flex-1 items-center justify-center gap-2 rounded-xl bg-[#075e54] px-4 text-base font-semibold text-white"
          >
            <MessageCircle aria-hidden="true" className="size-5" />
            WhatsApp
          </a>
        )}
      </div>
      {follow.isError && <FormAlert tone="error">{errorMessage(follow.error)}</FormAlert>}
    </div>
  )
}

function Tile({ post, slug, type }: { post: FeedPost; slug: string; type: Tab }) {
  const first = post.media[0]
  const isVideo = first?.media_type === 'VIDEO'
  const search = new URLSearchParams({ artiste: slug, ...(type ? { type } : {}) })
  return (
    <li>
      <Link
        to={`/publications/${post.id}?${search}`}
        aria-label={post.title}
        className="relative block aspect-[9/14] overflow-hidden bg-black focus-visible:outline-4 focus-visible:outline-accent-400"
      >
        {isVideo ? (
          <video src={`${first.url}#t=0.5`} muted playsInline preload="metadata" aria-hidden="true" tabIndex={-1} className="size-full object-cover" />
        ) : (
          <img src={first?.thumbnail_url ?? first?.url ?? undefined} alt="" loading="lazy" className="size-full object-cover" />
        )}
        {isVideo && <Play aria-hidden="true" className="absolute top-1.5 right-1.5 size-5 fill-white text-white drop-shadow" />}
        <span className="absolute bottom-1 left-1.5 inline-flex items-center gap-1 text-sm font-bold text-white drop-shadow">
          <Heart aria-hidden="true" className="size-4" /> {post.likes_count}
        </span>
      </Link>
    </li>
  )
}

function Grid({ slug, type }: { slug: string; type: Tab }) {
  const query = useInfiniteQuery({
    queryKey: ['feed', 'list', { author: slug, type }],
    initialPageParam: 1,
    queryFn: ({ pageParam }) => feedApi.list({ author: slug, type }, pageParam),
    getNextPageParam: (last, pages) => (last.next ? pages.length + 1 : undefined),
  })
  const posts = query.data?.pages.flatMap((page) => page.results) ?? []
  if (query.isPending) return <LoadingState />
  if (query.isError) return <FormAlert tone="error">{errorMessage(query.error)}</FormAlert>
  if (posts.length === 0) {
    return (
      <div className="flex flex-col items-center gap-2 py-12 text-muted">
        <Clapperboard aria-hidden="true" className="size-10" />
        <p className="text-lg">Rien à voir ici pour le moment.</p>
      </div>
    )
  }
  return (
    <>
      <ul className="grid grid-cols-3 gap-0.5">
        {posts.map((post) => (
          <Tile key={post.id} post={post} slug={slug} type={type} />
        ))}
      </ul>
      {query.hasNextPage && (
        <Button variant="secondary" className="mt-3 w-full" disabled={query.isFetchingNextPage} onClick={() => query.fetchNextPage()}>
          Voir plus
        </Button>
      )}
    </>
  )
}

/** Haut du profil façon réseau social (photo, compteurs, boutons) puis la grille des réalisations. */
export function ArtistSpace({ slug, name, info }: { slug: string; name: string; info: ReactNode }) {
  const [tab, setTab] = useState<Tab>('')
  const artist = useQuery({ queryKey: ['feed', 'artist', slug], queryFn: () => feedApi.artist(slug) })
  const data = artist.data

  return (
    <div className="space-y-4">
      <header className="flex flex-col items-center gap-3 text-center">
        {data?.photo_url ? (
          <img src={data.photo_url} alt="" className="size-28 rounded-full object-cover" />
        ) : (
          <span aria-hidden="true" className="flex size-28 items-center justify-center rounded-full bg-primary-700 text-4xl font-bold text-white">
            {name.slice(0, 1)}
          </span>
        )}
        <div>
          <h1 className="text-2xl font-bold text-primary-900">{name}</h1>
          {data && <p className="text-base text-muted">{[data.title, data.region].filter(Boolean).join(' · ')}</p>}
        </div>
        {data && (
          <>
            <dl className="flex justify-center gap-4">
              <Stat value={data.following} label="Abonnements" />
              <Stat value={data.followers} label="Abonnés" />
              <Stat value={data.likes} label="J’aime" />
            </dl>
            <Actions artist={data} />
            {data.bio && <p className="max-w-md text-base text-ink">{data.bio}</p>}
          </>
        )}
      </header>

      <div role="tablist" aria-label="Contenu du profil" className="flex border-b border-line">
        {TABS.map((item) => (
          <button
            key={item.key}
            type="button"
            role="tab"
            aria-selected={tab === item.key}
            onClick={() => setTab(item.key)}
            className={cn(
              'min-h-12 flex-1 border-b-4 text-base font-semibold',
              tab === item.key ? 'border-primary-700 text-primary-900' : 'border-transparent text-muted',
            )}
          >
            {item.label}
          </button>
        ))}
      </div>
      <div role="tabpanel">{tab === 'info' ? info : <Grid slug={slug} type={tab} />}</div>
    </div>
  )
}
