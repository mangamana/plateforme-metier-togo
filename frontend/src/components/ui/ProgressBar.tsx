import { cn } from '../../utils/cn'

/** Barre de progression accessible (la valeur est aussi annoncée en texte). */
export function ProgressBar({ value, label, className }: { value: number; label: string; className?: string }) {
  const clamped = Math.max(0, Math.min(100, Math.round(value)))
  return (
    <div className={cn('space-y-1.5', className)}>
      <div className="flex items-center justify-between text-sm">
        <span className="font-medium text-ink">{label}</span>
        <span className="font-semibold text-primary-800">{clamped} %</span>
      </div>
      <div
        role="progressbar"
        aria-label={label}
        aria-valuenow={clamped}
        aria-valuemin={0}
        aria-valuemax={100}
        className="h-2.5 overflow-hidden rounded-full bg-sand-200"
      >
        <div className="h-full rounded-full bg-primary-600 transition-[width]" style={{ width: `${clamped}%` }} />
      </div>
    </div>
  )
}
