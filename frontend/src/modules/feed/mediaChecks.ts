/** Contrôles faits sur le téléphone avant l'envoi, pour prévenir tout de suite. Le serveur revérifie tout. */
export const MAX_VIDEO_SECONDS = 60
export const MAX_VIDEO_MB = 50
export const MAX_PHOTOS = 6

export function isVideo(file: File): boolean {
  return file.type === 'video/mp4' || file.name.toLowerCase().endsWith('.mp4')
}

/** Durée d'une vidéo lue par le navigateur ; null si l'appareil ne sait pas la lire. */
export function videoDuration(file: File): Promise<number | null> {
  return new Promise((resolve) => {
    const url = URL.createObjectURL(file)
    const element = document.createElement('video')
    const done = (value: number | null) => {
      URL.revokeObjectURL(url)
      resolve(value)
    }
    element.preload = 'metadata'
    element.onloadedmetadata = () => done(Number.isFinite(element.duration) ? element.duration : null)
    element.onerror = () => done(null)
    element.src = url
  })
}

/** Message d'erreur en mots simples, ou null si la sélection est acceptable. */
export async function checkSelection(files: File[]): Promise<string | null> {
  if (files.length === 0) return null
  const videos = files.filter(isVideo)
  if (videos.length > 0 && files.length > 1) return 'Choisissez une seule vidéo, ou plusieurs photos. Pas les deux ensemble.'
  if (files.length > MAX_PHOTOS) return `Vous pouvez choisir ${MAX_PHOTOS} photos au maximum.`
  if (videos.length === 1) {
    const [video] = videos
    if (video.size > MAX_VIDEO_MB * 1024 * 1024) return `Cette vidéo est trop lourde (maximum ${MAX_VIDEO_MB} Mo).`
    const seconds = await videoDuration(video)
    if (seconds !== null && seconds > MAX_VIDEO_SECONDS) return `Cette vidéo est trop longue (maximum ${MAX_VIDEO_SECONDS} secondes).`
  }
  return null
}
