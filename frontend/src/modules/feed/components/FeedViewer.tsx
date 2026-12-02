import { ChevronDown, ChevronUp } from 'lucide-react'
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { LoadingState } from '../../../components/common/EmptyState'
import type { FeedPost } from '../../../types/phase10'
import { PostCard } from './PostCard'

/**
 * Défilement vertical plein écran, une publication par écran. La publication visible est « active » (sa vidéo
 * démarre) ; seules ses voisines chargent leurs médias.
 */
export function FeedViewer({
  posts,
  startIndex = 0,
  loadingMore = false,
  onNearEnd,
}: {
  posts: FeedPost[]
  startIndex?: number
  loadingMore?: boolean
  onNearEnd?: () => void
}) {
  const [muted, setMuted] = useState(true)
  const [activeIndex, setActiveIndex] = useState(startIndex)
  const scroller = useRef<HTMLDivElement>(null)
  const count = posts.length

  // Ouverture sur la publication demandée (depuis la grille d'un profil).
  useLayoutEffect(() => {
    const root = scroller.current
    if (root && startIndex > 0) root.scrollTop = startIndex * root.clientHeight
  }, [startIndex])

  useEffect(() => {
    const root = scroller.current
    if (!root || typeof IntersectionObserver === 'undefined') return
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) setActiveIndex(Number((entry.target as HTMLElement).dataset.index))
        }
      },
      { root, threshold: 0.6 },
    )
    root.querySelectorAll('[data-index]').forEach((element) => observer.observe(element))
    return () => observer.disconnect()
  }, [count])

  // On charge la suite avant d'arriver au bout.
  useEffect(() => {
    if (count > 0 && activeIndex >= count - 3) onNearEnd?.()
  }, [activeIndex, count, onNearEnd])

  const go = useCallback((step: number) => {
    const root = scroller.current
    if (root) root.scrollBy?.({ top: step * root.clientHeight, behavior: 'smooth' })
  }, [])

  return (
    <div className="relative size-full">
      <div
        ref={scroller}
        tabIndex={0}
        aria-label="Fil des réalisations"
        onKeyDown={(event) => {
          if (event.target !== event.currentTarget) return
          if (event.key === 'ArrowDown') {
            event.preventDefault()
            go(1)
          } else if (event.key === 'ArrowUp') {
            event.preventDefault()
            go(-1)
          }
        }}
        className="size-full snap-y snap-mandatory overflow-y-scroll overscroll-y-contain bg-black [scrollbar-width:none]"
      >
        {posts.map((post, index) => (
          <div key={post.id} data-index={index} className="h-full snap-start snap-always">
            <PostCard
              post={post}
              active={index === activeIndex}
              near={Math.abs(index - activeIndex) <= 1}
              muted={muted}
              onToggleMuted={() => setMuted((value) => !value)}
            />
          </div>
        ))}
        {loadingMore && <LoadingState label="Chargement de la suite…" />}
      </div>
      <div className="absolute top-1/2 -right-16 hidden -translate-y-1/2 flex-col gap-3 lg:flex">
        <button type="button" aria-label="Réalisation précédente" onClick={() => go(-1)} className="flex size-12 items-center justify-center rounded-full bg-white shadow">
          <ChevronUp aria-hidden="true" />
        </button>
        <button type="button" aria-label="Réalisation suivante" onClick={() => go(1)} className="flex size-12 items-center justify-center rounded-full bg-white shadow">
          <ChevronDown aria-hidden="true" />
        </button>
      </div>
    </div>
  )
}
