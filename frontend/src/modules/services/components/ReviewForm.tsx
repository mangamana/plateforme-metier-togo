import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { StarsInput } from '../../../components/common/Rating'
import { Button } from '../../../components/ui/Button'
import { Field, FormAlert, TextArea } from '../../../components/ui/Form'
import { ApiError } from '../../../services/api'
import { reviewsApi } from '../api'
import { REVIEW_CRITERIA } from '../labels'

const MAX_COMMENT = 1500

/** Évaluation d'une prestation terminée : notes de 1 à 5 par critère et commentaire facultatif. */
export function ReviewForm({ requestId, providerName }: { requestId: string; providerName: string }) {
  const queryClient = useQueryClient()
  const [ratings, setRatings] = useState({
    rating_overall: 0,
    rating_quality: 0,
    rating_timeliness: 0,
    rating_communication: 0,
    rating_professionalism: 0,
  })
  const [comment, setComment] = useState('')
  const [touched, setTouched] = useState(false)

  const send = useMutation({
    mutationFn: () => reviewsApi.create({ request: requestId, ...ratings, comment }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['requests'] }),
  })

  const complete = Object.values(ratings).every((value) => value >= 1)
  const commentTooLong = comment.length > MAX_COMMENT

  if (send.isSuccess) return <FormAlert tone="success">Merci, votre avis a été publié sur le profil de {providerName}.</FormAlert>

  return (
    <form
      noValidate
      className="space-y-4"
      onSubmit={(event) => {
        event.preventDefault()
        setTouched(true)
        if (complete && !commentTooLong) send.mutate()
      }}
    >
      <p className="text-sm text-muted">
        Votre avis aide les autres clients. Il est publié avec votre prénom et l’initiale de votre nom, et ne peut être
        déposé qu’une fois par prestation.
      </p>
      <StarsInput
        label="Note globale"
        value={ratings.rating_overall}
        onChange={(value) => setRatings({ ...ratings, rating_overall: value })}
      />
      <div className="grid gap-4 sm:grid-cols-2">
        {REVIEW_CRITERIA.map((criterion) => (
          <StarsInput
            key={criterion.key}
            label={criterion.label}
            value={ratings[criterion.key]}
            onChange={(value) => setRatings({ ...ratings, [criterion.key]: value })}
          />
        ))}
      </div>
      <Field label="Commentaire" optional error={commentTooLong ? `${MAX_COMMENT} caractères maximum.` : undefined}>
        {({ inputId, describedBy, invalid }) => (
          <TextArea
            id={inputId}
            rows={4}
            aria-describedby={describedBy}
            aria-invalid={invalid}
            value={comment}
            onChange={(event) => setComment(event.target.value)}
          />
        )}
      </Field>
      {touched && !complete && <FormAlert tone="error">Attribuez une note de 1 à 5 à chaque critère.</FormAlert>}
      {send.isError && (
        <FormAlert tone="error">{send.error instanceof ApiError ? send.error.message : 'Envoi impossible.'}</FormAlert>
      )}
      <Button type="submit" disabled={send.isPending}>
        {send.isPending ? 'Envoi…' : 'Publier mon avis'}
      </Button>
    </form>
  )
}
