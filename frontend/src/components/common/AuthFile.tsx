import { useQuery } from '@tanstack/react-query'
import { FileText } from 'lucide-react'
import { useState } from 'react'
import { apiClient } from '../../services/api'
import { formatFileSize } from '../../modules/services/labels'
import { cn } from '../../utils/cn'

/**
 * Les pièces jointes sont privées : pas d'URL publique, le fichier se récupère avec la session
 * (en-tête Authorization) puis s'affiche ou se télécharge via une URL locale (blob).
 */
function fetchBlob(path: string) {
  return apiClient.get<Blob>(path, { responseType: 'blob' }).then((r) => r.data)
}

function saveBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.append(link)
  link.click()
  link.remove()
  setTimeout(() => URL.revokeObjectURL(url), 10_000)
}

export function AuthImage({ path, alt, className }: { path: string; alt: string; className?: string }) {
  const { data, isError } = useQuery({
    queryKey: ['blob', path],
    queryFn: async () => URL.createObjectURL(await fetchBlob(path)),
    staleTime: Infinity,
    gcTime: 5 * 60_000,
  })
  if (isError) return <span className="text-xs text-muted">Image indisponible</span>
  if (!data) return <span className={cn('block animate-pulse rounded-lg bg-sand-100', className)} aria-hidden="true" />
  return <img src={data} alt={alt} className={className} />
}

/** Lecteur de message vocal : le fichier privé est récupéré avec la session puis lu localement. */
export function AuthAudio({ path, label }: { path: string; label: string }) {
  const { data, isError } = useQuery({
    queryKey: ['blob', path],
    queryFn: async () => URL.createObjectURL(await fetchBlob(path)),
    staleTime: Infinity,
    gcTime: 5 * 60_000,
  })
  if (isError) return <span className="text-xs">Message vocal indisponible</span>
  if (!data) return <span className="block h-10 w-56 animate-pulse rounded-lg bg-sand-100" aria-hidden="true" />
  return <audio controls preload="metadata" src={data} aria-label={label} className="h-10 max-w-full" />
}

export function AttachmentLink({
  path,
  name,
  size,
  kind,
}: {
  path: string
  name: string
  size?: number
  kind?: string
}) {
  const [failed, setFailed] = useState(false)
  const [busy, setBusy] = useState(false)

  if (kind === 'audio') return <AuthAudio path={path} label={name} />
  if (kind === 'image') {
    return <AuthImage path={path} alt={name} className="max-h-60 rounded-xl object-cover" />
  }
  return (
    <>
      <button
        type="button"
        disabled={busy}
        onClick={async () => {
          setBusy(true)
          setFailed(false)
          try {
            saveBlob(await fetchBlob(path), name)
          } catch {
            setFailed(true)
          } finally {
            setBusy(false)
          }
        }}
        className="inline-flex min-h-11 items-center gap-2 rounded-xl border border-line bg-white px-3 text-sm font-medium text-primary-800 hover:bg-primary-50"
      >
        <FileText aria-hidden="true" className="size-4 shrink-0" />
        <span className="truncate">{name}</span>
        {size != null && <span className="text-xs text-muted">({formatFileSize(size)})</span>}
      </button>
      {failed && (
        <span role="alert" className="ml-2 text-xs text-danger">
          Téléchargement impossible.
        </span>
      )}
    </>
  )
}
