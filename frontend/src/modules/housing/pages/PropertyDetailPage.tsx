import { useMutation, useQuery } from '@tanstack/react-query'
import { Bath, BedDouble, Droplets, House, Ruler, Zap } from 'lucide-react'
import { useState } from 'react'
import { useNavigate, useParams } from 'react-router'
import { ReportButton } from '../../../components/common/ReportButton'
import { ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Badge } from '../../../components/ui/Badge'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { Field, FormAlert, TextArea, TextInput } from '../../../components/ui/Form'
import { paths } from '../../../routes/paths'
import { errorMessage } from '../../../utils/errors'
import { formatDate } from '../../../utils/format'
import { useAuth } from '../../auth/useAuth'
import { housingApi } from '../api'
import { priceText } from '../format'

/** Demande de visite : le propriétaire accepte ou refuse ; l'adresse précise n'est donnée qu'après acceptation. */
function VisitForm({ propertyId }: { propertyId: string }) {
  const [when, setWhen] = useState('')
  const [message, setMessage] = useState('')
  const visit = useMutation({
    mutationFn: () => housingApi.requestVisit(propertyId, { scheduled_at: new Date(when).toISOString(), message }),
  })
  return (
    <Card className="space-y-3">
      <h2 className="text-xl font-bold text-primary-900">Je veux visiter</h2>
      <p className="text-base text-muted">Choisissez un jour et une heure (entre 7 h et 19 h). Le propriétaire vous répondra, et vous donnera l’adresse exacte s’il accepte.</p>
      {visit.isSuccess ? (
        <FormAlert tone="success">Votre demande est envoyée. Suivez la réponse dans « Mes visites ».</FormAlert>
      ) : (
        <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); if (when) visit.mutate() }}>
          <Field label="Jour et heure">{({ inputId }) => <TextInput id={inputId} type="datetime-local" required value={when} onChange={(e) => setWhen(e.target.value)} />}</Field>
          <Field label="Un mot pour le propriétaire" optional>{({ inputId }) => <TextArea id={inputId} rows={2} maxLength={500} value={message} onChange={(e) => setMessage(e.target.value)} />}</Field>
          {visit.isError && <FormAlert tone="error">{errorMessage(visit.error)}</FormAlert>}
          <Button type="submit" size="lg" disabled={visit.isPending}>Envoyer ma demande de visite</Button>
        </form>
      )}
    </Card>
  )
}

function Fact({ icon: Icon, text }: { icon: typeof Bath; text: string }) {
  return (
    <li className="flex items-center gap-2 rounded-2xl bg-sand-100 px-3 py-2 text-base">
      <Icon aria-hidden="true" className="size-5 text-primary-700" />
      {text}
    </li>
  )
}

export function PropertyDetailPage() {
  const { id = '' } = useParams()
  const { status } = useAuth()
  const navigate = useNavigate()
  const [photo, setPhoto] = useState(0)
  const property = useQuery({ queryKey: ['housing', 'property', id], queryFn: () => housingApi.get(id) })
  const contact = useMutation({
    mutationFn: () => housingApi.contact(id),
    onSuccess: (conversation) => navigate(paths.conversation.replace(':id', conversation)),
  })
  if (property.isPending) return <Container className="py-8"><LoadingState /></Container>
  if (property.isError) return <Container className="py-8"><ErrorState error={property.error} onRetry={() => property.refetch()} /></Container>
  const item = property.data
  const signedIn = status === 'authenticated'
  const main = item.photos[photo]

  return (
    <Container className="grid gap-6 py-8 lg:grid-cols-[1fr_24rem]">
      <article className="space-y-4">
        {main?.url ? (
          <img src={main.url} alt={item.title} className="max-h-[28rem] w-full rounded-3xl object-cover" />
        ) : (
          <div className="flex h-60 items-center justify-center rounded-3xl bg-sand-100 text-muted"><House aria-hidden="true" className="size-14" /></div>
        )}
        {item.photos.length > 1 && (
          <ul className="flex gap-2 overflow-x-auto pb-1" aria-label="Photos du logement">
            {item.photos.map((p, index) => (
              <li key={p.id}>
                <button type="button" onClick={() => setPhoto(index)} aria-label={`Voir la photo ${index + 1}`} aria-current={index === photo} className={`size-20 overflow-hidden rounded-xl border-2 ${index === photo ? 'border-primary-600' : 'border-line'}`}>
                  {p.thumbnail_url && <img src={p.thumbnail_url} alt="" className="size-full object-cover" />}
                </button>
              </li>
            ))}
          </ul>
        )}
        <div className="flex flex-wrap gap-1.5">
          <Badge tone={item.offer === 'RENT' ? 'success' : 'accent'}>{item.offer_label}</Badge>
          <Badge>{item.type_label}</Badge>
          {item.status !== 'PUBLISHED' && <Badge tone="warning">{item.status_label}</Badge>}
        </div>
        <h1 className="text-3xl font-bold text-primary-900">{item.title}</h1>
        <p className="text-2xl font-bold text-ink">{priceText(item)} <span className="text-base font-normal text-muted">(prix indicatif)</span></p>
        {item.offer === 'RENT' && item.deposit_months > 0 && <p className="text-lg">Caution : {item.deposit_months} mois de loyer</p>}
        <ul className="flex flex-wrap gap-2">
          {item.bedrooms > 0 && <Fact icon={BedDouble} text={`${item.bedrooms} chambre${item.bedrooms > 1 ? 's' : ''}`} />}
          {item.bathrooms > 0 && <Fact icon={Bath} text={`${item.bathrooms} salle${item.bathrooms > 1 ? 's' : ''} d’eau`} />}
          {item.surface_m2 && <Fact icon={Ruler} text={`${item.surface_m2} m²`} />}
          {item.has_water && <Fact icon={Droplets} text="Eau courante" />}
          {item.has_electricity && <Fact icon={Zap} text="Électricité" />}
          {item.furnished && <Fact icon={House} text="Meublé" />}
        </ul>
        <p className="whitespace-pre-line text-lg text-ink">{item.description}</p>
        <p className="text-base text-muted">{[item.neighborhood, item.location_label].filter(Boolean).join(' · ')}{item.available_from ? ` · Disponible à partir du ${formatDate(item.available_from)}` : ''}</p>
        {item.is_mine && item.address_details && <FormAlert tone="info">Adresse précise (visible de vous seul) : {item.address_details}</FormAlert>}
        {item.status_note && <FormAlert tone="info">{item.status_note}</FormAlert>}
      </article>

      <aside className="space-y-4">
        <Card className="space-y-3">
          <p className="text-base text-muted">Proposé par <strong className="text-ink">{item.owner.name}</strong></p>
          <p className="text-sm text-muted">Aucun paiement n’est fait sur la plateforme. Ne payez jamais avant d’avoir visité et signé un accord.</p>
          {item.is_mine ? (
            <ButtonLink to="/mes-logements" variant="secondary">Gérer mes logements</ButtonLink>
          ) : signedIn ? (
            <>
              <Button variant="secondary" onClick={() => contact.mutate()} disabled={contact.isPending || item.status !== 'PUBLISHED'}>Écrire au propriétaire</Button>
              {contact.isError && <FormAlert tone="error">{errorMessage(contact.error)}</FormAlert>}
            </>
          ) : (
            <ButtonLink to={paths.login} size="lg">Se connecter pour visiter</ButtonLink>
          )}
        </Card>
        {signedIn && !item.is_mine && item.status === 'PUBLISHED' && <VisitForm propertyId={item.id} />}
        {signedIn && !item.is_mine && item.status === 'PUBLISHED' && <ReportButton targetType="property" targetId={item.id} />}
      </aside>
    </Container>
  )
}
