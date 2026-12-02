import { Play, Volume2, VolumeX } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import type { PostMedia as Media } from '../../../types/phase10'

/** Une photo, plusieurs photos (défilement latéral) ou une vidéo qui démarre seule quand elle est à l'écran. */
export function PostMedia({
  media,
  title,
  active,
  near,
  muted,
  onToggleMuted,
  onDoubleTap,
}: {
  media: Media[]
  title: string
  active: boolean
  near: boolean
  muted: boolean
  onToggleMuted: () => void
  onDoubleTap: () => void
}) {
  const video = media.find((item) => item.media_type === 'VIDEO')
  if (video) {
    return (
      <VideoPlayer media={video} title={title} active={active} near={near} muted={muted} onToggleMuted={onToggleMuted} onDoubleTap={onDoubleTap} />
    )
  }
  return <Photos media={media} title={title} near={near} onDoubleTap={onDoubleTap} />
}

/** Une image en hauteur remplit l'écran ; une image en largeur est montrée en entier. */
const fit = (width: number | null, height: number | null) => (width && height && height > width ? 'object-cover' : 'object-contain')

function Photos({ media, title, near, onDoubleTap }: { media: Media[]; title: string; near: boolean; onDoubleTap: () => void }) {
  const [index, setIndex] = useState(0)
  if (!near) return <div className="size-full bg-ink" />
  return (
    <div className="relative size-full bg-black" onDoubleClick={onDoubleTap}>
      <div
        className="flex size-full snap-x snap-mandatory overflow-x-auto overscroll-x-contain"
        onScroll={(event) => {
          const box = event.currentTarget
          setIndex(Math.round(box.scrollLeft / Math.max(box.clientWidth, 1)))
        }}
      >
        {media.map((item, position) => (
          <img
            key={item.id}
            src={item.url ?? undefined}
            alt={`${title} — photo ${position + 1} sur ${media.length}`}
            loading={position === 0 ? 'eager' : 'lazy'}
            className={`size-full min-w-full snap-center ${fit(item.width, item.height)}`}
          />
        ))}
      </div>
      {media.length > 1 && (
        <p
          className="absolute top-16 right-3 rounded-full bg-ink/60 px-3 py-1 text-sm font-semibold text-white"
          aria-hidden="true"
        >
          {index + 1} / {media.length}
        </p>
      )}
    </div>
  )
}

function VideoPlayer({
  media,
  title,
  active,
  near,
  muted,
  onToggleMuted,
  onDoubleTap,
}: {
  media: Media
  title: string
  active: boolean
  near: boolean
  muted: boolean
  onToggleMuted: () => void
  onDoubleTap: () => void
}) {
  const ref = useRef<HTMLVideoElement>(null)
  const tap = useRef<number | undefined>(undefined)
  const [progress, setProgress] = useState(0)
  const [portrait, setPortrait] = useState(true)

  // Un appui : pause ou lecture. Deux appuis rapprochés : « J'aime ».
  const onTap = () => {
    if (tap.current !== undefined) {
      window.clearTimeout(tap.current)
      tap.current = undefined
      onDoubleTap()
      return
    }
    tap.current = window.setTimeout(() => {
      tap.current = undefined
      setPaused((value) => !value)
    }, 250)
  }
  useEffect(() => () => window.clearTimeout(tap.current), [])
  const [paused, setPaused] = useState(false)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    const element = ref.current
    if (!element) return
    element.muted = muted
  }, [muted, near])

  useEffect(() => {
    const element = ref.current
    if (!element) return
    if (active && !paused) {
      // Le navigateur peut refuser la lecture automatique : la personne appuiera sur l'écran.
      const attempt = element.play?.()
      if (attempt && typeof attempt.catch === 'function') attempt.catch(() => setPaused(true))
    } else {
      element.pause?.()
      if (!active && element.currentTime) element.currentTime = 0
    }
  }, [active, paused, near])

  // Quand la publication cesse d'être celle à l'écran, la pause demandée est oubliée.
  useEffect(() => () => setPaused(false), [active])

  if (!near) return <div className="size-full bg-ink" />
  if (failed) {
    return (
      <div className="flex size-full items-center justify-center bg-ink p-8 text-center text-lg text-white">
        Cette vidéo ne peut pas être lue sur cet appareil.
      </div>
    )
  }
  return (
    <div className="relative size-full bg-ink">
      <video
        ref={ref}
        src={media.url ?? undefined}
        aria-label={title}
        className={`size-full ${portrait ? 'object-cover' : 'object-contain'}`}
        onLoadedMetadata={(event) => setPortrait(event.currentTarget.videoHeight >= event.currentTarget.videoWidth)}
        onTimeUpdate={(event) => {
          const element = event.currentTarget
          setProgress(element.duration ? element.currentTime / element.duration : 0)
        }}
        loop
        playsInline
        muted
        preload={active ? 'auto' : 'metadata'}
        onError={() => setFailed(true)}
      />
      <button
        type="button"
        aria-label={paused ? 'Lancer la vidéo' : 'Mettre la vidéo en pause'}
        onClick={onTap}
        className="absolute inset-0 flex items-center justify-center focus-visible:outline-4 focus-visible:outline-accent-400"
      >
        {paused && <Play aria-hidden="true" className="size-20 rounded-full bg-ink/50 p-4 text-white" />}
      </button>
      <button
        type="button"
        onClick={onToggleMuted}
        aria-label={muted ? 'Activer le son' : 'Couper le son'}
        className="absolute top-16 right-3 flex size-12 items-center justify-center rounded-full bg-ink/60 text-white"
      >
        {muted ? <VolumeX aria-hidden="true" className="size-6" /> : <Volume2 aria-hidden="true" className="size-6" />}
      </button>
      <div aria-hidden="true" className="absolute inset-x-0 bottom-0 z-10 h-1 bg-white/30">
        <div className="h-full bg-white" style={{ width: `${progress * 100}%` }} />
      </div>
    </div>
  )
}
