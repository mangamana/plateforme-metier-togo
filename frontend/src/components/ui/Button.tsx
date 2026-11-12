import type { ButtonHTMLAttributes } from 'react'
import { Link, type LinkProps } from 'react-router'
import { cn } from '../../utils/cn'

type Variant = 'primary' | 'accent' | 'secondary' | 'ghost'
type Size = 'md' | 'lg'

const base =
  'inline-flex items-center justify-center gap-2 rounded-xl font-semibold transition-colors ' +
  'disabled:cursor-not-allowed disabled:opacity-60'

const variants: Record<Variant, string> = {
  primary: 'bg-primary-700 text-white hover:bg-primary-800',
  accent: 'bg-accent-500 text-ink hover:bg-accent-400',
  secondary: 'border border-line bg-white text-ink hover:bg-sand-100',
  ghost: 'text-primary-800 hover:bg-primary-50',
}

const sizes: Record<Size, string> = {
  md: 'min-h-12 px-5 text-base',
  lg: 'min-h-14 px-6 text-lg',
}

type StyleProps = { variant?: Variant; size?: Size }

function buttonClasses({ variant = 'primary', size = 'md' }: StyleProps = {}, extra?: string) {
  return cn(base, variants[variant], sizes[size], extra)
}

export function Button({
  variant,
  size,
  className,
  type = 'button',
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & StyleProps) {
  return <button type={type} className={buttonClasses({ variant, size }, className)} {...props} />
}

export function ButtonLink({ variant, size, className, ...props }: LinkProps & StyleProps) {
  return <Link className={buttonClasses({ variant, size }, className)} {...props} />
}
