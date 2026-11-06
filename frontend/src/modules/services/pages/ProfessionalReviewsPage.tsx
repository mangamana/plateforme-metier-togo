import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Star } from 'lucide-react'
import { useState } from 'react'
import { EmptyState, ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { errorMessage } from '../../../utils/errors'
import { Pagination } from '../../../components/common/Pagination'
import { Button } from '../../../components/ui/Button'
import { Container } from '../../../components/ui/Container'
import { Field, FormAlert, TextArea } from '../../../components/ui/Form'
import type { Review } from '../../../types/services'
import { reviewsApi } from '../api'
import { ProGate } from '../components/ClientGate'
import { ReviewCard } from '../components/ReviewsSection'

export function ProfessionalReviewsPage() {
  return (
    <ProGate>
      <Reviews />
    </ProGate>
  )
}

function ReplyForm({ review }: { review: Review }) {
  const queryClient = useQueryClient()
  const [text, setText] = useState('')
  const reply = useMutation({
    mutationFn: () => reviewsApi.reply(review.id, text.trim()),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['reviews'] }),
  })
  return (
    <form
      className="mt-2 space-y-2 pl-2"
      onSubmit={(event) => {
        event.preventDefault()
        if (text.trim()) reply.mutate()
      }}
    >
      <Field label="Répondre publiquement (une seule réponse possible)">
        {({ inputId }) => <TextArea id={inputId} rows={2} maxLength={1000} value={text} onChange={(event) => setText(event.target.value)} />}
      </Field>
      {reply.isError && <FormAlert tone="error">{errorMessage(reply.error)}</FormAlert>}
      <Button type="submit" variant="secondary" disabled={reply.isPending || !text.trim()}>
        {reply.isPending ? 'Envoi…' : 'Publier ma réponse'}
      </Button>
    </form>
  )
}

function Reviews() {
  const [page, setPage] = useState(1)
  const reviews = useQuery({
    queryKey: ['reviews', 'received', page],
    queryFn: () => reviewsApi.list({ scope: 'received', page }),
  })

  return (
    <Container className="max-w-3xl space-y-6 py-8">
      <div>
        <p className="text-sm font-medium text-accent-700">Espace professionnel</p>
        <h1 className="text-2xl font-bold text-primary-900">Avis reçus</h1>
      </div>
      {reviews.isPending && <LoadingState label="Chargement des avis…" />}
      {reviews.isError && <ErrorState error={reviews.error} onRetry={() => reviews.refetch()} />}
      {reviews.data && reviews.data.count === 0 && (
        <EmptyState icon={Star} title="Aucun avis pour le moment">
          Après chaque prestation terminée, votre client peut vous évaluer. Les avis apparaissent aussi sur votre profil
          public.
        </EmptyState>
      )}
      {reviews.data && reviews.data.count > 0 && (
        <>
          <ul className="space-y-4">
            {reviews.data.results.map((review) => (
              <li key={review.id}>
                <ReviewCard review={review} />
                {!review.reply && <ReplyForm review={review} />}
              </li>
            ))}
          </ul>
          <Pagination page={page} count={reviews.data.count} onChange={setPage} />
        </>
      )}
    </Container>
  )
}
