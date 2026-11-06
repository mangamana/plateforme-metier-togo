/** Éléments communs du Super Dashboard : en-tête, tableaux, motif obligatoire, graphiques accessibles. */
import { useState, type ReactNode } from 'react'
import { ConfirmDialog } from '../../components/common/ConfirmDialog'
import { Field, TextArea } from '../../components/ui/Form'
import { FormAlert } from '../../components/ui/Form'
import { cn } from '../../utils/cn'
import type { Point } from '../../types/admin'

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: string; actions?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <p className="text-sm font-medium text-accent-700">Administration</p>
        <h1 className="text-2xl font-bold text-primary-900">{title}</h1>
        {subtitle && <p className="mt-1 max-w-3xl text-sm text-muted">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  )
}

export type Column<T> = { header: string; cell: (row: T) => ReactNode; className?: string }

/** Tableau responsive : défilement horizontal sur mobile, en-têtes associés aux cellules. */
export function DataTable<T>({ caption, columns, rows, rowKey }: { caption: string; columns: Column<T>[]; rows: T[]; rowKey: (row: T) => string }) {
  return (
    <div className="overflow-x-auto rounded-2xl border border-line bg-white">
      <table className="w-full min-w-[640px] text-left text-sm">
        <caption className="sr-only">{caption}</caption>
        <thead className="bg-sand-50 text-xs uppercase text-muted">
          <tr>{columns.map((column) => <th key={column.header} scope="col" className="px-3 py-2">{column.header}</th>)}</tr>
        </thead>
        <tbody className="divide-y divide-line">
          {rows.map((row) => (
            <tr key={rowKey(row)}>
              {columns.map((column) => <td key={column.header} className={cn('px-3 py-2 align-top', column.className)}>{column.cell(row)}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

/** Confirmation d'une action sensible, avec motif (obligatoire ou non) et, pour les actions les plus sensibles, mot de passe. */
export function ReasonDialog({
  title,
  confirmLabel,
  description,
  requireReason = true,
  requirePassword = false,
  danger,
  busy,
  error,
  onCancel,
  onConfirm,
}: {
  title: string
  confirmLabel: string
  description?: ReactNode
  requireReason?: boolean
  requirePassword?: boolean
  danger?: boolean
  busy?: boolean
  error?: string | null
  onCancel: () => void
  onConfirm: (reason: string, password: string) => void
}) {
  const [reason, setReason] = useState('')
  const [password, setPassword] = useState('')
  const missing = (requireReason && !reason.trim()) || (requirePassword && !password)
  return (
    <ConfirmDialog open title={title} confirmLabel={confirmLabel} danger={danger} busy={busy || missing} onCancel={onCancel} onConfirm={() => !missing && onConfirm(reason.trim(), password)}>
      {description}
      <Field label={requireReason ? 'Motif (obligatoire, journalisé)' : 'Motif (facultatif, journalisé)'}>
        {({ inputId }) => <TextArea id={inputId} rows={3} maxLength={255} value={reason} onChange={(e) => setReason(e.target.value)} />}
      </Field>
      {requirePassword && (
        <Field label="Confirmez avec votre mot de passe">
          {({ inputId }) => <input id={inputId} type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} className="min-h-11 w-full rounded-xl border border-line px-3" />}
        </Field>
      )}
      {error && <FormAlert tone="error">{error}</FormAlert>}
    </ConfirmDialog>
  )
}

/** Histogramme en barres : alternative textuelle complète pour les lecteurs d'écran. */
export function BarChart({ title, points, unit = '' }: { title: string; points: Point[]; unit?: string }) {
  const max = Math.max(1, ...points.map((p) => p.count))
  const total = points.reduce((sum, p) => sum + p.count, 0)
  return (
    <figure className="space-y-2">
      <figcaption className="text-sm font-semibold text-primary-900">
        {title} <span className="font-normal text-muted">· {total} sur la période</span>
      </figcaption>
      {points.length === 0 ? (
        <p className="text-sm text-muted">Aucune donnée sur cette période.</p>
      ) : (
        <>
          <div className="flex h-32 items-end gap-1" aria-hidden="true">
            {points.map((point) => (
              <div key={point.date} title={`${point.date} : ${point.count}${unit}`} className="flex-1 rounded-t bg-primary-600" style={{ height: `${Math.max(4, (point.count / max) * 100)}%` }} />
            ))}
          </div>
          <details className="text-xs text-muted">
            <summary className="cursor-pointer">Voir les valeurs</summary>
            <ul className="mt-1 grid grid-cols-2 gap-x-4 sm:grid-cols-3">
              {points.map((point) => <li key={point.date}>{point.date} : <strong>{point.count}</strong></li>)}
            </ul>
          </details>
        </>
      )}
    </figure>
  )
}

export function HorizontalBars({ title, rows }: { title: string; rows: { label: string; count: number }[] }) {
  const max = Math.max(1, ...rows.map((r) => r.count))
  return (
    <figure className="space-y-2">
      <figcaption className="text-sm font-semibold text-primary-900">{title}</figcaption>
      {rows.length === 0 && <p className="text-sm text-muted">Aucune donnée.</p>}
      <ul className="space-y-1.5">
        {rows.map((row) => (
          <li key={row.label} className="text-sm">
            <div className="flex justify-between"><span>{row.label}</span><strong>{row.count}</strong></div>
            <div className="h-2 rounded-full bg-sand-200"><div className="h-2 rounded-full bg-accent-500" style={{ width: `${(row.count / max) * 100}%` }} /></div>
          </li>
        ))}
      </ul>
    </figure>
  )
}
