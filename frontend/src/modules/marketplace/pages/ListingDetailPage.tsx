import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Package } from 'lucide-react'
import { useState } from 'react'
import { useNavigate, useParams } from 'react-router'
import { ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Badge } from '../../../components/ui/Badge'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { Field, FormAlert, SelectInput, TextArea, TextInput } from '../../../components/ui/Form'
import { useT } from '../../../i18n/context'
import { paths } from '../../../routes/paths'
import { apiClient } from '../../../services/api'
import { errorMessage } from '../../../utils/errors'
import { formatDate } from '../../../utils/format'
import { useAuth } from '../../auth/useAuth'
import { marketplaceApi } from '../api'
import { priceLabel } from '../format'

const REPORT_CATEGORIES = [
  ['SCAM', 'Tentative d’escroquerie'], ['FALSE_CONTENT', 'Contenu mensonger'], ['INAPPROPRIATE', 'Contenu inapproprié'], ['OTHER', 'Autre'],
]

function ReportForm({ listingId }: { listingId: string }) {
  const [category, setCategory] = useState('SCAM')
  const [description, setDescription] = useState('')
  const report = useMutation({
    mutationFn: () => apiClient.post('/reports/', { target_type: 'listing', target_id: listingId, category, description }),
  })
  if (report.isSuccess) return <FormAlert tone="success">Merci, votre signalement sera examiné par l’administration.</FormAlert>
  return (
    <details className="text-sm">
      <summary className="cursor-pointer font-medium text-muted">Signaler cette annonce</summary>
      <form className="mt-2 space-y-2" onSubmit={(e) => { e.preventDefault(); report.mutate() }}>
        <Field label="Motif">
          {({ inputId }) => <SelectInput id={inputId} value={category} onChange={(e) => setCategory(e.target.value)}>{REPORT_CATEGORIES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</SelectInput>}
        </Field>
        <Field label="Précisions" optional>{({ inputId }) => <TextArea id={inputId} rows={2} maxLength={1000} value={description} onChange={(e) => setDescription(e.target.value)} />}</Field>
        {report.isError && <FormAlert tone="error">{errorMessage(report.error)}</FormAlert>}
        <Button type="submit" variant="secondary" disabled={report.isPending}>Envoyer le signalement</Button>
      </form>
    </details>
  )
}

function ReservationForm({ listingId }: { listingId: string }) {
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const [message, setMessage] = useState('')
  const booked = useQuery({ queryKey: ['marketplace', 'availability', listingId], queryFn: () => marketplaceApi.availability(listingId) })
  const queryClient = useQueryClient()
  const reserve = useMutation({
    mutationFn: () => marketplaceApi.reserve(listingId, { start_date: start, end_date: end, message }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['marketplace'] }),
  })
  return (
    <Card className="space-y-3">
      <h2 className="font-semibold text-primary-900">Demander une réservation</h2>
      <p className="text-sm text-muted">Le propriétaire doit accepter votre demande : elle n’est confirmée qu’à ce moment.</p>
      {booked.data && booked.data.length > 0 && (
        <div>
          <p className="text-sm font-medium">Périodes déjà réservées</p>
          <ul className="list-disc pl-5 text-sm text-muted">{booked.data.map((b) => <li key={b.start_date + b.end_date}>du {formatDate(b.start_date)} au {formatDate(b.end_date)}</li>)}</ul>
        </div>
      )}
      <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); reserve.mutate() }}>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Du">{({ inputId }) => <TextInput id={inputId} type="date" required value={start} onChange={(e) => setStart(e.target.value)} />}</Field>
          <Field label="Au (inclus)">{({ inputId }) => <TextInput id={inputId} type="date" required value={end} onChange={(e) => setEnd(e.target.value)} />}</Field>
        </div>
        <Field label="Message" optional>{({ inputId }) => <TextArea id={inputId} rows={2} maxLength={500} value={message} onChange={(e) => setMessage(e.target.value)} />}</Field>
        {reserve.isError && <FormAlert tone="error">{errorMessage(reserve.error)}</FormAlert>}
        {reserve.isSuccess && <FormAlert tone="success">Demande envoyée. Suivez-la dans « Mes réservations ».</FormAlert>}
        <Button type="submit" disabled={reserve.isPending}>Envoyer la demande</Button>
      </form>
    </Card>
  )
}

export function ListingDetailPage() {
  const { id = '' } = useParams()
  const { t } = useT()
  const { status } = useAuth()
  const navigate = useNavigate()
  const listing = useQuery({ queryKey: ['marketplace', 'listing', id], queryFn: () => marketplaceApi.get(id) })
  const contact = useMutation({
    mutationFn: () => marketplaceApi.contact(id),
    onSuccess: (conversation) => navigate(paths.conversation.replace(':id', conversation)),
  })
  if (listing.isPending) return <Container className="py-8"><LoadingState /></Container>
  if (listing.isError) return <Container className="py-8"><ErrorState error={listing.error} onRetry={() => listing.refetch()} /></Container>
  const item = listing.data
  const signedIn = status === 'authenticated'

  return (
    <Container className="grid gap-6 py-8 lg:grid-cols-[1fr_22rem]">
      <article className="space-y-4">
        {item.cover_url ? (
          <img src={item.cover_url} alt={item.title} className="max-h-96 w-full rounded-2xl object-cover" />
        ) : (
          <div className="flex h-56 items-center justify-center rounded-2xl bg-sand-100 text-muted"><Package aria-hidden="true" className="size-12" /></div>
        )}
        <div className="flex flex-wrap gap-1.5"><Badge tone="success">{item.kind_label}</Badge><Badge>{item.condition_label}</Badge>{item.status !== 'PUBLISHED' && <Badge tone="warning">{item.status_label}</Badge>}</div>
        <h1 className="text-2xl font-bold text-primary-900">{item.title}</h1>
        <p className="text-xl font-semibold text-ink">{priceLabel(item)} <span className="text-sm font-normal text-muted">(prix indicatif)</span></p>
        <p className="whitespace-pre-line text-ink">{item.description}</p>
        <p className="text-sm text-muted">{[item.category_name, item.location_label, item.locality_details].filter(Boolean).join(' · ')}</p>
        {item.status_note && <FormAlert tone="info">{item.status_note}</FormAlert>}
      </article>
      <aside className="space-y-4">
        <Card className="space-y-3">
          <p className="text-sm text-muted">Proposé par <strong className="text-ink">{item.owner.name}</strong></p>
          <p className="text-xs text-muted">{t('market.noPayment')}</p>
          {item.is_mine ? (
            <ButtonLink to="/mes-annonces" variant="secondary">Gérer mes annonces</ButtonLink>
          ) : signedIn ? (
            <>
              <Button onClick={() => contact.mutate()} disabled={contact.isPending || item.status !== 'PUBLISHED'}>{t('market.contact')}</Button>
              {contact.isError && <FormAlert tone="error">{errorMessage(contact.error)}</FormAlert>}
            </>
          ) : (
            <ButtonLink to={paths.login}>Se connecter pour contacter</ButtonLink>
          )}
        </Card>
        {item.kind === 'RENTAL' && item.status === 'PUBLISHED' && !item.is_mine && (signedIn ? <ReservationForm listingId={item.id} /> : null)}
        {signedIn && !item.is_mine && item.status === 'PUBLISHED' && <ReportForm listingId={item.id} />}
      </aside>
    </Container>
  )
}
