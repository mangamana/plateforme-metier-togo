import { Star } from 'lucide-react'
import { useId } from 'react'
import type { Reputation } from '../../types/services'
import { cn } from '../../utils/cn'

/** Affichage d'une note sur 5 (lecture seule). */
export function Stars({ value, className }: { value: number | null; className?: string }) {
  const rounded = value == null ? 0 : Math.round(value)
  return (
    <span
      className={cn('inline-flex items-center gap-0.5', className)}
      role="img"
      aria-label={value == null ? 'Pas encore noté' : `Note : ${value.toString().replace('.', ',')} sur 5`}
    >
      {[1, 2, 3, 4, 5].map((n) => (
        <Star
          key={n}
          aria-hidden="true"
          className={cn('size-4', n <= rounded ? 'fill-accent-500 text-accent-500' : 'text-line')}
        />
      ))}
    </span>
  )
}

/** « 4,5 (12 avis) » ou « Pas encore d'avis ». */
export function ReputationLine({ reputation }: { reputation: Reputation }) {
  if (reputation.count === 0) return <span className="text-xs text-muted">Pas encore d’avis</span>
  return (
    <span className="inline-flex items-center gap-1.5 text-sm">
      <Stars value={reputation.average} />
      <strong>{reputation.average?.toString().replace('.', ',')}</strong>
      <span className="text-muted">
        ({reputation.count} avis
        {reputation.completed_jobs
          ? ` · ${reputation.completed_jobs} prestation${reputation.completed_jobs > 1 ? 's' : ''}`
          : ''}
        )
      </span>
    </span>
  )
}

/** Saisie d'une note de 1 à 5 (boutons radio accessibles au clavier). */
export function StarsInput({
  label,
  value,
  onChange,
}: {
  label: string
  value: number
  onChange: (value: number) => void
}) {
  const name = useId()
  return (
    <fieldset className="space-y-1">
      <legend className="text-sm font-medium text-ink">{label}</legend>
      <div className="flex gap-1">
        {[1, 2, 3, 4, 5].map((n) => (
          <label key={n} className="cursor-pointer">
            <input
              type="radio"
              name={name}
              value={n}
              checked={value === n}
              onChange={() => onChange(n)}
              className="peer sr-only"
              aria-label={`${n} sur 5`}
            />
            <Star
              aria-hidden="true"
              className={cn(
                'size-8 rounded p-0.5 peer-focus-visible:ring-2 peer-focus-visible:ring-primary-500',
                n <= value ? 'fill-accent-500 text-accent-500' : 'text-line',
              )}
            />
          </label>
        ))}
      </div>
    </fieldset>
  )
}
