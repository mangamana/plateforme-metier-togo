import type { ReactNode } from 'react'
import { cn } from '../../utils/cn'

type Tone = 'neutral' | 'primary' | 'accent' | 'success' | 'danger' | 'warning'

const tones: Record<Tone, string> = {
  neutral: 'bg-sand-100 text-muted border-line',
  primary: 'bg-primary-50 text-primary-800 border-primary-200',
  accent: 'bg-accent-50 text-accent-800 border-accent-200',
  success: 'bg-primary-50 text-success border-primary-200',
  danger: 'bg-red-50 text-danger border-red-200',
  warning: 'bg-amber-50 text-warning border-amber-200',
}

export function Badge({
  tone = 'neutral',
  icon,
  children,
  className,
}: {
  tone?: Tone
  icon?: ReactNode
  children: ReactNode
  className?: string
}) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium',
        tones[tone],
        className,
      )}
    >
      {icon}
      {children}
    </span>
  )
}
