import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { apiClient } from '../../services/api'
import { errorMessage } from '../../utils/errors'
import { Button } from '../ui/Button'
import { Field, FormAlert, SelectInput, TextArea } from '../ui/Form'

const CATEGORIES = [
  ['SCAM', 'Tentative d’escroquerie'],
  ['FALSE_CONTENT', 'Information fausse'],
  ['INAPPROPRIATE', 'Contenu inapproprié'],
  ['OTHER', 'Autre'],
]

/** « Signaler » : prévient l'administration (un seul signalement par personne et par contenu). */
export function ReportButton({ targetType, targetId }: { targetType: string; targetId: string }) {
  const [category, setCategory] = useState('SCAM')
  const [description, setDescription] = useState('')
  const report = useMutation({
    mutationFn: () => apiClient.post('/reports/', { target_type: targetType, target_id: targetId, category, description }),
  })
  if (report.isSuccess) return <FormAlert tone="success">Merci, l’équipe va examiner votre signalement.</FormAlert>
  return (
    <details>
      <summary className="min-h-12 cursor-pointer py-3 font-medium text-muted">Signaler un problème</summary>
      <form className="mt-2 space-y-3" onSubmit={(e) => { e.preventDefault(); report.mutate() }}>
        <Field label="Quel est le problème ?">
          {({ inputId }) => <SelectInput id={inputId} value={category} onChange={(e) => setCategory(e.target.value)}>{CATEGORIES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</SelectInput>}
        </Field>
        <Field label="Précisions" optional>{({ inputId }) => <TextArea id={inputId} rows={2} maxLength={1000} value={description} onChange={(e) => setDescription(e.target.value)} />}</Field>
        {report.isError && <FormAlert tone="error">{errorMessage(report.error)}</FormAlert>}
        <Button type="submit" variant="secondary" disabled={report.isPending}>Envoyer</Button>
      </form>
    </details>
  )
}
