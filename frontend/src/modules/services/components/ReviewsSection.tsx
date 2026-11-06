import { useMutation, useQuery } from '@tanstack/react-query'
import { Flag } from 'lucide-react'
import { useState } from 'react'
import { Pagination } from '../../../components/common/Pagination'
import { Stars } from '../../../components/common/Rating'
import { ConfirmDialog } from '../../../components/common/ConfirmDialog'
import { Button } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Field, FormAlert, SelectInput, TextArea } from '../../../components/ui/Form'
import type { Review } from '../../../types/services'
import { useAuth } from '../../auth/useAuth'
import { reviewsApi } from '../api'
import { REVIEW_CRITERIA, formatDateTime } from '../labels'
import {  } from '../../../components/common/EmptyState'
import { errorMessage } from '../../../utils/errors'

const SORTS = [
  { value: 'recent', label: 'Plus récents' },
  { value: 'best', label: 'Mieux notés' },
  { value: 'worst', label: 'Moins bien notés' },
]
const REASONS = [
  { value: 'ABUSIVE', label: 'Propos injurieux ou abusifs' },
  { value: 'FALSE', label: 'Avis mensonger ou sans prestation réelle' },
  { value: 'PERSONAL_DATA', label: 'Données personnelles' },
  { value: 'OTHER', label: 'Autre' },
]

export function ReviewCard({ review, onReport }: { review: Review; onReport?: (review: Review) => void }) {
  return (
    <Card className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Stars value={review.rating_overall} />
          <strong className="text-sm">{review.author_name}</strong>
        </div>
        <time className="text-xs text-muted" dateTime={review.created_at}>
          {formatDateTime(review.created_at)}
        </time>
      </div>
      <p className="text-xs text-muted">Pour : {review.request_title}</p>
      {review.comment && <p className="whitespace-pre-line text-sm">{review.comment}</p>}
      <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
        {REVIEW_CRITERIA.map((criterion) => (
          <li key={criterion.key}>
            {criterion.label} : <strong>{review[criterion.key]}/5</strong>
          </li>
        ))}
      </ul>
      {review.reply && (
        <div className="rounded-xl bg-sand-50 px-3 py-2 text-sm">
          <p className="font-medium text-primary-900">Réponse du professionnel</p>
          <p className="whitespace-pre-line">{review.reply}</p>
        </div>
      )}
      {onReport && !review.is_mine && (
        <Button variant="ghost" className="min-h-9 text-xs" onClick={() => onReport(review)}>
          <Flag aria-hidden="true" className="size-3.5" />
          Signaler cet avis
        </Button>
      )}
    </Card>
  )
}

/** Avis publiés d'un profil public : moyenne, détail par critère, tri, signalement. */
export function ReviewsSection({ slug }: { slug: string }) {
  const { status } = useAuth()
  const [ordering, setOrdering] = useState('recent')
  const [page, setPage] = useState(1)
  const [reporting, setReporting] = useState<Review | null>(null)
  const [reason, setReason] = useState('ABUSIVE')
  const [details, setDetails] = useState('')
  const [reported, setReported] = useState(false)
  const reviews = useQuery({
    queryKey: ['profile-reviews', slug, ordering, page],
    queryFn: () => reviewsApi.forProfile(slug, { ordering, page }),
  })
  const report = useMutation({
    mutationFn: () => reviewsApi.report((reporting as Review).id, { reason, details }),
    onSuccess: () => {
      setReporting(null)
      setReported(true)
    },
  })

  if (reviews.isPending) return <p className="text-sm text-muted">Chargement des avis…</p>
  if (reviews.isError) return <FormAlert tone="error">Impossible de charger les avis.</FormAlert>
  const { summary } = reviews.data

  return (
    <div className="space-y-4">
      {summary.count === 0 ? (
        <p className="text-sm text-muted">Ce professionnel n’a pas encore reçu d’avis.</p>
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-4">
            <p className="text-4xl font-bold text-primary-800">{summary.average?.toString().replace('.', ',')}</p>
            <div>
              <Stars value={summary.average} />
              <p className="text-sm text-muted">
                {summary.count} avis · {summary.completed_jobs} prestation{summary.completed_jobs > 1 ? 's' : ''} terminée
                {summary.completed_jobs > 1 ? 's' : ''}
              </p>
            </div>
          </div>
          <div className="max-w-xs">
            <Field label="Trier les avis">
              {({ inputId }) => (
                <SelectInput
                  id={inputId}
                  value={ordering}
                  onChange={(event) => {
                    setOrdering(event.target.value)
                    setPage(1)
                  }}
                >
                  {SORTS.map((sort) => (
                    <option key={sort.value} value={sort.value}>
                      {sort.label}
                    </option>
                  ))}
                </SelectInput>
              )}
            </Field>
          </div>
          {reported && <FormAlert tone="success">Merci, votre signalement sera examiné par la modération.</FormAlert>}
          <ul className="space-y-3">
            {reviews.data.results.map((review) => (
              <li key={review.id}>
                <ReviewCard review={review} onReport={status === 'authenticated' ? setReporting : undefined} />
              </li>
            ))}
          </ul>
          <Pagination page={page} count={reviews.data.count} onChange={setPage} />
        </>
      )}
      <ConfirmDialog
        open={reporting !== null}
        title="Signaler cet avis"
        confirmLabel="Envoyer le signalement"
        busy={report.isPending}
        onCancel={() => setReporting(null)}
        onConfirm={() => report.mutate()}
      >
        <Field label="Motif">
          {({ inputId }) => (
            <SelectInput id={inputId} value={reason} onChange={(event) => setReason(event.target.value)}>
              {REASONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </SelectInput>
          )}
        </Field>
        <Field label="Précisions" optional>
          {({ inputId }) => <TextArea id={inputId} rows={3} maxLength={1000} value={details} onChange={(event) => setDetails(event.target.value)} />}
        </Field>
        {report.isError && <FormAlert tone="error">{errorMessage(report.error)}</FormAlert>}
      </ConfirmDialog>
    </div>
  )
}
