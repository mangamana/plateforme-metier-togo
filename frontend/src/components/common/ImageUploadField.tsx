import { ImagePlus, LoaderCircle, Trash2 } from 'lucide-react'
import { useId, useRef, useState } from 'react'
import { ApiError } from '../../services/api'
import { compressImage } from '../../utils/compressImage'
import { cn } from '../../utils/cn'
import { Button } from '../ui/Button'

export const IMAGE_ACCEPT = 'image/jpeg,image/png,image/webp'

/**
 * Choix d'une image avec aperçu : compression locale puis envoi immédiat.
 * Les erreurs du serveur (format, taille) sont affichées sous le champ.
 */
export function ImageUploadField({
  label,
  imageUrl,
  onUpload,
  onRemove,
  shape = 'square',
  hint = 'JPG, PNG ou WebP. L’image est allégée avant l’envoi.',
}: {
  label: string
  imageUrl: string | null
  onUpload: (file: File) => Promise<unknown>
  onRemove?: () => Promise<unknown>
  shape?: 'square' | 'round' | 'wide'
  hint?: string
}) {
  const inputId = useId()
  const inputRef = useRef<HTMLInputElement>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const run = async (action: () => Promise<unknown>) => {
    setBusy(true)
    setError(null)
    try {
      await action()
    } catch (exc) {
      const detail = exc instanceof ApiError ? (exc.fields?.file?.join(' ') ?? exc.message) : 'Envoi impossible.'
      setError(detail)
    } finally {
      setBusy(false)
      if (inputRef.current) inputRef.current.value = ''
    }
  }

  return (
    <div className="space-y-2">
      <span className="block text-sm font-medium text-ink">{label}</span>
      <div className="flex flex-wrap items-center gap-4">
        <div
          className={cn(
            'flex shrink-0 items-center justify-center overflow-hidden border border-line bg-sand-100',
            shape === 'round' && 'size-24 rounded-full',
            shape === 'square' && 'size-24 rounded-2xl',
            shape === 'wide' && 'h-24 w-44 rounded-2xl',
          )}
        >
          {imageUrl ? (
            <img src={imageUrl} alt={label} className="size-full object-cover" loading="lazy" />
          ) : (
            <ImagePlus aria-hidden="true" className="size-7 text-muted" />
          )}
        </div>
        <div className="flex flex-col gap-2">
          <label
            htmlFor={inputId}
            className={cn(
              'inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-xl border border-line bg-white px-4 text-sm font-semibold hover:bg-sand-100',
              busy && 'pointer-events-none opacity-60',
            )}
          >
            {busy ? <LoaderCircle aria-hidden="true" className="size-4 animate-spin" /> : <ImagePlus aria-hidden="true" className="size-4" />}
            {busy ? 'Envoi…' : imageUrl ? 'Changer' : 'Choisir une image'}
          </label>
          <input
            ref={inputRef}
            id={inputId}
            type="file"
            accept={IMAGE_ACCEPT}
            className="sr-only"
            aria-label={`${label} : choisir un fichier`}
            onChange={(event) => {
              const file = event.target.files?.[0]
              if (file) void run(async () => onUpload(await compressImage(file)))
            }}
          />
          {imageUrl && onRemove && (
            <Button variant="ghost" className="min-h-9 px-2" disabled={busy} onClick={() => void run(onRemove)}>
              <Trash2 aria-hidden="true" className="size-4" />
              Retirer
            </Button>
          )}
        </div>
      </div>
      <p className="text-xs text-muted">{hint}</p>
      {error && (
        <p role="alert" className="text-sm text-danger">
          {error}
        </p>
      )}
    </div>
  )
}
