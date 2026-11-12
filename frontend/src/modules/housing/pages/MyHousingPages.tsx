import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarDays, House } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'
import { EmptyState, ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Badge } from '../../../components/ui/Badge'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { Field, FormAlert, TextInput } from '../../../components/ui/Form'
import type { Visit } from '../../../types/phase9'
import { errorMessage } from '../../../utils/errors'
import { formatDateTime } from '../../services/labels'
import { housingApi } from '../api'
import { priceText } from '../format'

const tone = (status: string) => (status === 'ACCEPTED' || status === 'PUBLISHED' ? 'success' : status === 'PENDING' ? 'warning' : status === 'SUSPENDED' ? 'danger' : 'neutral') as 'success' | 'warning' | 'danger' | 'neutral'

function VisitRow({ visit, role }: { visit: Visit; role: 'visitor' | 'owner' }) {
  const queryClient = useQueryClient()
  const [note, setNote] = useState('')
  const decide = useMutation({
    mutationFn: (action: 'accept' | 'decline' | 'cancel') => housingApi.decide(visit.id, action, note),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['housing', 'visits'] }),
  })
  const pending = visit.status === 'PENDING'
  return (
    <li>
      <Card className="space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Link to={`/logements/${visit.property}`} className="text-lg font-bold text-primary-900 hover:underline">{visit.property_title}</Link>
          <Badge tone={tone(visit.status)}>{visit.status_label}</Badge>
        </div>
        <p className="text-lg">Le {formatDateTime(visit.scheduled_at)}</p>
        <p className="text-base text-muted">{role === 'owner' ? `Visiteur : ${visit.visitor_name}` : `Propriétaire : ${visit.property_owner}`}</p>
        {visit.message && <p className="text-base">« {visit.message} »</p>}
        {visit.owner_note && <p className="text-base">Réponse : {visit.owner_note}</p>}
        {role === 'visitor' && visit.status === 'ACCEPTED' && visit.address_details && (
          <FormAlert tone="success">Adresse du logement : {visit.address_details}</FormAlert>
        )}
        {decide.isError && <FormAlert tone="error">{errorMessage(decide.error)}</FormAlert>}
        {role === 'owner' && pending && (
          <div className="space-y-2">
            <Field label="Un mot pour le visiteur" optional>{({ inputId }) => <TextInput id={inputId} maxLength={300} value={note} onChange={(e) => setNote(e.target.value)} />}</Field>
            <div className="flex gap-2">
              <Button onClick={() => decide.mutate('accept')} disabled={decide.isPending}>Accepter la visite</Button>
              <Button variant="secondary" onClick={() => decide.mutate('decline')} disabled={decide.isPending}>Refuser</Button>
            </div>
          </div>
        )}
        {role === 'visitor' && (pending || visit.status === 'ACCEPTED') && (
          <Button variant="secondary" onClick={() => decide.mutate('cancel')} disabled={decide.isPending}>Annuler ma visite</Button>
        )}
      </Card>
    </li>
  )
}

function VisitList({ role }: { role: 'visitor' | 'owner' }) {
  const list = useQuery({ queryKey: ['housing', 'visits', role], queryFn: () => housingApi.visits(role) })
  return (
    <div className="space-y-3">
      {list.isPending && <LoadingState />}
      {list.isError && <ErrorState error={list.error} onRetry={() => list.refetch()} />}
      {list.data?.count === 0 && <EmptyState icon={CalendarDays} title="Aucune visite">{role === 'owner' ? 'Les demandes de visite apparaîtront ici.' : 'Choisissez un logement puis demandez à le visiter.'}</EmptyState>}
      <ul className="space-y-3">{list.data?.results.map((v) => <VisitRow key={v.id} visit={v} role={role} />)}</ul>
    </div>
  )
}

export function MyVisitsPage() {
  return (
    <Container className="max-w-3xl space-y-4 py-8">
      <h1 className="text-3xl font-bold text-primary-900">Mes visites</h1>
      <p className="text-lg text-muted">Les logements que vous avez demandé à visiter.</p>
      <VisitList role="visitor" />
      <ButtonLink to="/logements" variant="secondary">Chercher un autre logement</ButtonLink>
    </Container>
  )
}

/** Espace du bailleur : ses logements et les demandes de visite reçues. */
export function MyPropertiesPage() {
  const queryClient = useQueryClient()
  const mine = useQuery({ queryKey: ['housing', 'mine'], queryFn: housingApi.mine })
  const act = useMutation({
    mutationFn: ({ id, action }: { id: string; action: 'publish' | 'close' }) => housingApi.action(id, action),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['housing'] }),
  })
  return (
    <Container className="max-w-3xl space-y-6 py-8">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-3xl font-bold text-primary-900">Mes logements</h1>
        <ButtonLink to="/logements/nouveau">Publier un logement</ButtonLink>
      </div>
      {act.isError && <FormAlert tone="error">{errorMessage(act.error)}</FormAlert>}
      {mine.isPending && <LoadingState />}
      {mine.isError && <ErrorState error={mine.error} onRetry={() => mine.refetch()} />}
      {mine.data?.count === 0 && <EmptyState icon={House} title="Aucun logement">Publiez votre premier logement à louer ou à vendre.</EmptyState>}
      <ul className="space-y-3">
        {mine.data?.results.map((p) => (
          <li key={p.id}>
            <Card className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <Link to={`/logements/${p.id}`} className="text-lg font-bold text-primary-900 hover:underline">{p.title}</Link>
                <Badge tone={tone(p.status)}>{p.status_label}</Badge>
              </div>
              <p className="text-base text-muted">{p.offer_label} · {priceText(p)} · {p.photos.length} photo(s)</p>
              {p.status_note && <p className="text-base text-danger">{p.status_note}</p>}
              <div className="flex flex-wrap gap-2">
                {p.status !== 'CLOSED' && <ButtonLink to={`/logements/${p.id}/modifier`} variant="secondary">Modifier et photos</ButtonLink>}
                {(p.status === 'DRAFT' || p.status === 'CLOSED') && <Button onClick={() => act.mutate({ id: p.id, action: 'publish' })} disabled={act.isPending}>Publier</Button>}
                {(p.status === 'PUBLISHED' || p.status === 'DRAFT') && <Button variant="secondary" onClick={() => act.mutate({ id: p.id, action: 'close' })} disabled={act.isPending}>{p.offer === 'RENT' ? 'Déjà loué / retirer' : 'Déjà vendu / retirer'}</Button>}
              </div>
            </Card>
          </li>
        ))}
      </ul>
      <section aria-labelledby="received-title" className="space-y-3">
        <h2 id="received-title" className="text-2xl font-bold text-primary-900">Demandes de visite reçues</h2>
        <VisitList role="owner" />
      </section>
    </Container>
  )
}
