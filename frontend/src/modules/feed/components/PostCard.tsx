import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Bookmark, Heart, MessageCircle, MessageSquareText, MoreHorizontal, Plus, Share2 } from 'lucide-react'
import { useRef, useState, type ReactNode } from 'react'
import { Link, useNavigate } from 'react-router'
import type { FeedPost } from '../../../types/phase10'
import { cn } from '../../../utils/cn'
import { errorMessage } from '../../../utils/errors'
import { feedApi, patchArtist, patchPost } from '../api'
import { useRequireLogin } from '../useRequireLogin'
import { CommentsSheet } from './CommentsSheet'
import { PostMedia } from './PostMedia'
import { PostMenu } from './PostMenu'

function RailButton({
  label,
  text,
  active,
  onClick,
  disabled,
  children,
}: {
  label: string
  text: string | number
  active?: boolean
  onClick: () => void
  disabled?: boolean
  children: ReactNode
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      aria-label={label}
      aria-pressed={active}
      className="flex min-h-14 w-16 flex-col items-center justify-center text-white drop-shadow-[0_1px_3px_rgba(0,0,0,0.8)] disabled:opacity-60"
    >
      {children}
      <span className="text-xs font-semibold">{text}</span>
    </button>
  )
}

/** Une réalisation en plein écran, disposée comme sur les applications de vidéos courtes. */
export function PostCard({
  post,
  active,
  near,
  muted,
  onToggleMuted,
}: {
  post: FeedPost
  active: boolean
  near: boolean
  muted: boolean
  onToggleMuted: () => void
}) {
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const requireLogin = useRequireLogin()
  const [expanded, setExpanded] = useState(false)
  const [menu, setMenu] = useState(false)
  const [commenting, setCommenting] = useState(false)
  const [heart, setHeart] = useState(0)
  const [notice, setNotice] = useState('')
  const timer = useRef<number | undefined>(undefined)

  const say = (text: string) => {
    setNotice(text)
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => setNotice(''), 3500)
  }

  const toggle = useMutation({
    mutationFn: ({ kind, on }: { kind: 'like' | 'save'; on: boolean }) => feedApi.toggle(post.id, kind, on),
    onSuccess: (updated) => patchPost(queryClient, updated),
    onError: (error) => say(errorMessage(error)),
  })
  const follow = useMutation({
    mutationFn: () => feedApi.follow(post.author.slug, true),
    onSuccess: (artist) => patchArtist(queryClient, artist),
    onError: (error) => say(errorMessage(error)),
  })
  const contact = useMutation({
    mutationFn: () => feedApi.contact(post.id),
    onSuccess: (conversation) => navigate(`/messages/${conversation}`),
    onError: (error) => say(errorMessage(error)),
  })

  const doubleTap = () =>
    requireLogin(() => {
      setHeart((value) => value + 1)
      if (!post.liked) toggle.mutate({ kind: 'like', on: true })
    })

  const share = async () => {
    const url = `${window.location.origin}/publications/${post.id}`
    try {
      if (typeof navigator.share === 'function') await navigator.share({ title: post.title, url })
      else {
        await navigator.clipboard.writeText(url)
        say('Lien copié. Vous pouvez le coller dans WhatsApp.')
      }
    } catch {
      /* partage annulé par la personne : rien à faire */
    }
  }

  const place = [post.profession?.name, post.location_label || post.author.region].filter(Boolean).join(' · ')
  const long = post.caption.length > 90

  return (
    <article aria-label={post.title} className="relative size-full snap-start snap-always overflow-hidden bg-black">
      <PostMedia
        media={post.media}
        title={post.title}
        active={active}
        near={near}
        muted={muted}
        onToggleMuted={onToggleMuted}
        onDoubleTap={doubleTap}
      />
      {heart > 0 && (
        <Heart
          key={heart}
          aria-hidden="true"
          onAnimationEnd={() => setHeart(0)}
          className="pointer-events-none absolute inset-0 m-auto size-32 animate-[ping_0.8s_ease-out_1_forwards] fill-red-500 text-red-500"
        />
      )}

      <div className="pointer-events-none absolute inset-x-0 bottom-0 flex items-end gap-2 bg-gradient-to-t from-black/80 via-black/30 to-transparent px-3 pt-24 pb-4 text-white">
        <div className="pointer-events-auto min-w-0 flex-1 space-y-1.5 drop-shadow">
          <Link to={`/professionnels/${post.author.slug}`} className="inline-flex min-h-10 items-center text-lg font-bold">
            {post.author.name}
          </Link>
          {place && <p className="truncate text-sm text-white/85">{place}</p>}
          <p className={cn('text-base leading-snug whitespace-pre-line', !expanded && 'line-clamp-2')}>{post.caption}</p>
          {long && (
            <button type="button" onClick={() => setExpanded((value) => !value)} className="min-h-10 text-base font-bold">
              {expanded ? 'Voir moins' : 'Voir plus'}
            </button>
          )}
        </div>

        <div className="pointer-events-auto flex shrink-0 flex-col items-center gap-1">
          <div className="relative mb-3">
            <Link to={`/professionnels/${post.author.slug}`} aria-label={`Profil de ${post.author.name}`} className="block">
              {post.author.photo_url ? (
                <img src={post.author.photo_url} alt="" className="size-14 rounded-full border-2 border-white object-cover" />
              ) : (
                <span aria-hidden="true" className="flex size-14 items-center justify-center rounded-full border-2 border-white bg-primary-700 text-xl font-bold">
                  {post.author.name.slice(0, 1)}
                </span>
              )}
            </Link>
            {!post.is_mine && !post.author.followed && (
              <button
                type="button"
                aria-label={`Suivre ${post.author.name}`}
                disabled={follow.isPending}
                onClick={() => requireLogin(() => follow.mutate())}
                className="absolute -bottom-3 left-1/2 flex size-7 -translate-x-1/2 items-center justify-center rounded-full bg-red-600 text-white"
              >
                <Plus aria-hidden="true" className="size-5" />
              </button>
            )}
          </div>
          <RailButton
            label={`J’aime ${post.likes_count}`}
            text={post.likes_count}
            active={post.liked}
            disabled={toggle.isPending}
            onClick={() => requireLogin(() => toggle.mutate({ kind: 'like', on: !post.liked }))}
          >
            <Heart aria-hidden="true" className={cn('size-9 fill-white/90', post.liked && 'fill-red-500 text-red-500')} />
          </RailButton>
          <RailButton label={`Commentaires ${post.comments_count}`} text={post.comments_count} onClick={() => setCommenting(true)}>
            <MessageSquareText aria-hidden="true" className="size-9" />
          </RailButton>
          <RailButton
            label={post.saved ? 'Gardée' : 'Garder'}
            text={post.saves_count}
            active={post.saved}
            disabled={toggle.isPending}
            onClick={() => requireLogin(() => toggle.mutate({ kind: 'save', on: !post.saved }))}
          >
            <Bookmark aria-hidden="true" className={cn('size-9', post.saved && 'fill-accent-400 text-accent-400')} />
          </RailButton>
          {!post.is_mine && (
            <RailButton label="Écrire" text="Écrire" disabled={contact.isPending} onClick={() => requireLogin(() => contact.mutate())}>
              <MessageCircle aria-hidden="true" className="size-9" />
            </RailButton>
          )}
          <RailButton label="Partager" text="Partager" onClick={share}>
            <Share2 aria-hidden="true" className="size-8" />
          </RailButton>
          <RailButton label="Plus" text="" onClick={() => setMenu(true)}>
            <MoreHorizontal aria-hidden="true" className="size-8" />
          </RailButton>
        </div>
      </div>

      {notice && (
        <p role="status" className="absolute inset-x-4 top-20 z-20 rounded-xl bg-white px-4 py-3 text-center text-base font-semibold text-ink shadow-lg">
          {notice}
        </p>
      )}
      <PostMenu post={post} open={menu} onClose={() => setMenu(false)} />
      {commenting && <CommentsSheet post={post} onClose={() => setCommenting(false)} />}
    </article>
  )
}
