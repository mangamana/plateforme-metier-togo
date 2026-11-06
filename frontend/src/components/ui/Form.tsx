/**
 * Éléments de formulaire accessibles : libellé associé, message d'erreur annoncé
 * (aria-describedby / aria-invalid), zones tactiles d'au moins 44 px.
 */
import { CircleAlert, CircleCheck, Eye, EyeOff, Info } from 'lucide-react'
import {
  forwardRef,
  useId,
  useState,
  type InputHTMLAttributes,
  type ReactNode,
  type SelectHTMLAttributes,
  type TextareaHTMLAttributes,
} from 'react'
import { cn } from '../../utils/cn'

const inputClasses =
  'min-h-11 w-full rounded-xl border border-line bg-white px-3 text-base text-ink placeholder:text-muted ' +
  'focus:border-primary-600 focus:outline-none focus:ring-2 focus:ring-primary-200 ' +
  'aria-[invalid=true]:border-danger disabled:bg-sand-100'

type FieldProps = {
  label: string
  error?: string
  hint?: ReactNode
  optional?: boolean
  children: (ids: { inputId: string; describedBy?: string; invalid: boolean }) => ReactNode
}

export function Field({ label, error, hint, optional, children }: FieldProps) {
  const inputId = useId()
  const hintId = `${inputId}-hint`
  const errorId = `${inputId}-error`
  const describedBy = [hint ? hintId : null, error ? errorId : null].filter(Boolean).join(' ') || undefined

  return (
    <div className="space-y-1.5">
      <label htmlFor={inputId} className="block text-sm font-medium text-ink">
        {label}
        {optional && <span className="font-normal text-muted"> (facultatif)</span>}
      </label>
      {children({ inputId, describedBy, invalid: Boolean(error) })}
      {hint && !error && (
        <p id={hintId} className="text-xs text-muted">
          {hint}
        </p>
      )}
      {error && (
        <p id={errorId} className="flex items-start gap-1 text-sm text-danger">
          <CircleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
          {error}
        </p>
      )}
    </div>
  )
}

export const TextInput = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(
  function TextInput({ className, ...props }, ref) {
    return <input ref={ref} className={cn(inputClasses, className)} {...props} />
  },
)

export const SelectInput = forwardRef<HTMLSelectElement, SelectHTMLAttributes<HTMLSelectElement>>(
  function SelectInput({ className, ...props }, ref) {
    return <select ref={ref} className={cn(inputClasses, 'pr-8', className)} {...props} />
  },
)

/** Champ mot de passe avec bouton afficher / masquer. */
export const PasswordInput = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(
  function PasswordInput({ className, ...props }, ref) {
    const [visible, setVisible] = useState(false)
    return (
      <div className="relative">
        <input
          ref={ref}
          type={visible ? 'text' : 'password'}
          className={cn(inputClasses, 'pr-12', className)}
          {...props}
        />
        <button
          type="button"
          onClick={() => setVisible((value) => !value)}
          aria-label={visible ? 'Masquer le mot de passe' : 'Afficher le mot de passe'}
          aria-pressed={visible}
          className="absolute inset-y-0 right-0 flex w-11 items-center justify-center text-muted hover:text-ink"
        >
          {visible ? <EyeOff aria-hidden="true" className="size-5" /> : <Eye aria-hidden="true" className="size-5" />}
        </button>
      </div>
    )
  },
)

type AlertTone = 'error' | 'success' | 'info'

const alertStyles: Record<AlertTone, string> = {
  error: 'border-red-200 bg-red-50 text-danger',
  success: 'border-primary-200 bg-primary-50 text-primary-900',
  info: 'border-accent-200 bg-accent-50 text-ink',
}

const alertIcons: Record<AlertTone, ReactNode> = {
  error: <CircleAlert aria-hidden="true" className="mt-0.5 size-5 shrink-0" />,
  success: <CircleCheck aria-hidden="true" className="mt-0.5 size-5 shrink-0" />,
  info: <Info aria-hidden="true" className="mt-0.5 size-5 shrink-0" />,
}

/** Message global d'un formulaire, annoncé aux lecteurs d'écran. */
export function FormAlert({ tone, children, className }: { tone: AlertTone; children: ReactNode; className?: string }) {
  return (
    <div
      role={tone === 'error' ? 'alert' : 'status'}
      className={cn('flex gap-2 rounded-xl border px-4 py-3 text-sm', alertStyles[tone], className)}
    >
      {alertIcons[tone]}
      <div>{children}</div>
    </div>
  )
}

export const TextArea = forwardRef<HTMLTextAreaElement, TextareaHTMLAttributes<HTMLTextAreaElement>>(
  function TextArea({ className, ...props }, ref) {
    return (
      <textarea
        ref={ref}
        className={cn(inputClasses, 'min-h-28 py-2 leading-relaxed', className)}
        {...props}
      />
    )
  },
)

/** Case à cocher avec libellé cliquable. */
export const Checkbox = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement> & { label: ReactNode }>(
  function Checkbox({ label, className, ...props }, ref) {
    return (
      <label className={cn('flex min-h-11 cursor-pointer items-center gap-3 text-sm', className)}>
        <input ref={ref} type="checkbox" className="size-5 shrink-0 accent-primary-700" {...props} />
        <span>{label}</span>
      </label>
    )
  },
)
