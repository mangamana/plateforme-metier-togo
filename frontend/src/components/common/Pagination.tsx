import { ChevronLeft, ChevronRight } from 'lucide-react'
import { Button } from '../ui/Button'

export const PAGE_SIZE = 20

export function Pagination({
  page,
  count,
  onChange,
  pageSize = PAGE_SIZE,
}: {
  page: number
  count: number
  onChange: (page: number) => void
  pageSize?: number
}) {
  const pages = Math.max(1, Math.ceil(count / pageSize))
  if (pages <= 1) return null
  return (
    <nav aria-label="Pagination" className="flex items-center justify-between gap-3 pt-2">
      <Button variant="secondary" disabled={page <= 1} onClick={() => onChange(page - 1)}>
        <ChevronLeft aria-hidden="true" className="size-4" />
        Précédent
      </Button>
      <span className="text-sm text-muted">
        Page {page} sur {pages}
      </span>
      <Button variant="secondary" disabled={page >= pages} onClick={() => onChange(page + 1)}>
        Suivant
        <ChevronRight aria-hidden="true" className="size-4" />
      </Button>
    </nav>
  )
}
