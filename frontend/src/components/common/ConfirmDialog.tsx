import { useEffect, useId, useRef, type ReactNode } from 'react'
import { Button } from '../ui/Button'

/**
 * Boîte de confirmation accessible (élément <dialog> natif : focus piégé, Échap pour fermer).
 * Utilisée avant toute action irréversible : annuler, accepter une proposition, retirer…
 */
export function ConfirmDialog({
  open,
  title,
  children,
  confirmLabel,
  danger,
  busy,
  onConfirm,
  onCancel,
}: {
  open: boolean
  title: string
  children?: ReactNode
  confirmLabel: string
  danger?: boolean
  busy?: boolean
  onConfirm: () => void
  onCancel: () => void
}) {
  const ref = useRef<HTMLDialogElement>(null)
  const titleId = useId()

  useEffect(() => {
    const dialog = ref.current
    if (!dialog) return
    if (open && !dialog.open) {
      if (typeof dialog.showModal === 'function') dialog.showModal()
      else dialog.setAttribute('open', '')
    }
    if (!open && dialog.open) dialog.close()
  }, [open])

  if (!open) return null
  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onCancel={(event) => {
        event.preventDefault()
        onCancel()
      }}
      className="m-auto w-[calc(100%-2rem)] max-w-md rounded-2xl border border-line bg-white p-6 shadow-xl backdrop:bg-ink/50"
    >
      <h2 id={titleId} className="text-lg font-bold text-primary-900">
        {title}
      </h2>
      {children && <div className="mt-2 space-y-3 text-sm text-muted">{children}</div>}
      <div className="mt-6 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
        <Button variant="secondary" onClick={onCancel} disabled={busy}>
          Retour
        </Button>
        <Button
          onClick={onConfirm}
          disabled={busy}
          className={danger ? 'bg-danger hover:bg-red-800' : undefined}
        >
          {busy ? 'Patientez…' : confirmLabel}
        </Button>
      </div>
    </dialog>
  )
}
