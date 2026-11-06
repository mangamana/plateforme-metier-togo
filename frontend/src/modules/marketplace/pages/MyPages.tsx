import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarDays, Package } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { EmptyState, ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Badge } from '../../../components/ui/Badge'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { Field, FormAlert, SelectInput, TextArea, TextInput } from '../../../components/ui/Form'
import type { Reservation } from '../../../types/phase8'
import { errorMessage } from '../../../utils/errors'
import { formatDate } from '../../../utils/format'
import { useCategories, useRegions } from '../../referentials/api'
import { marketplaceApi, type ListingPayload } from '../api'
import { priceLabel } from '../format'

const CONDITIONS = [['NEW', 'Neuf'], ['GOOD', 'Bon état'], ['USED', 'Usagé'], ['TO_REPAIR', 'À réparer']]
const PERIODS = [['DAY', 'par jour'], ['WEEK', 'par semaine'], ['MONTH', 'par mois']]

/** Création et modification d'une annonce (brouillon jusqu'à sa publication). */
export function ListingFormPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const categories = useCategories()
  const regions = useRegions()
  const existing = useQuery({ queryKey: ['marketplace', 'listing', id], queryFn: () => marketplaceApi.get(id as string), enabled: Boolean(id) })
  const [form, setForm] = useState<ListingPayload & { photo?: File | null }>({
    kind: 'SALE', title: '', description: '', category: 0, price: 0, rental_period: '', condition: 'GOOD', location: null, locality_details: '',
  })
  const [loadedFor, setLoadedFor] = useState<string | null>(null)
  if (existing.data && loadedFor !== existing.data.id) {
    const l = existing.data
    setLoadedFor(l.id)
    setForm({ kind: l.kind, title: l.title, description: l.description, category: l.category, price: l.price, rental_period: l.rental_period, condition: l.condition, location: l.location, locality_details: l.locality_details })
  }
  const set = <K extends keyof typeof form>(key: K, value: (typeof form)[K]) => setForm((f) => ({ ...f, [key]: value }))

  const save = useMutation({
    mutationFn: async () => {
      const { photo, ...payload } = form
      const saved = id ? await marketplaceApi.update(id, payload) : await marketplaceApi.create(payload)
      if (photo) await marketplaceApi.cover(saved.id, photo)
      return saved
    },
    onSuccess: async (saved) => {
      await queryClient.invalidateQueries({ queryKey: ['marketplace'] })
      navigate(`/marketplace/${saved.id}`)
    },
  })

  return (
    <Container className="max-w-2xl space-y-4 py-8">
      <h1 className="text-2xl font-bold text-primary-900">{id ? 'Modifier l’annonce' : 'Publier une annonce'}</h1>
      <p className="text-sm text-muted">Votre annonce reste en brouillon jusqu’à sa publication. Le prix est indicatif : aucun paiement n’est effectué sur la plateforme.</p>
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate() }}>
        {!id && (
          <Field label="Type d’annonce">
            {({ inputId }) => <SelectInput id={inputId} value={form.kind} onChange={(e) => set('kind', e.target.value)}><option value="SALE">Vente</option><option value="RENTAL">Location</option></SelectInput>}
          </Field>
        )}
        <Field label="Titre">{({ inputId }) => <TextInput id={inputId} required minLength={5} maxLength={140} value={form.title} onChange={(e) => set('title', e.target.value)} />}</Field>
        <Field label="Description" hint="20 caractères minimum : état, caractéristiques, conditions.">{({ inputId }) => <TextArea id={inputId} required minLength={20} rows={5} maxLength={4000} value={form.description} onChange={(e) => set('description', e.target.value)} />}</Field>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Catégorie">
            {({ inputId }) => (
              <SelectInput id={inputId} required value={form.category || ''} onChange={(e) => set('category', Number(e.target.value))}>
                <option value="">Choisir…</option>
                {categories.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </SelectInput>
            )}
          </Field>
          <Field label="État">{({ inputId }) => <SelectInput id={inputId} value={form.condition} onChange={(e) => set('condition', e.target.value)}>{CONDITIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</SelectInput>}</Field>
          <Field label="Prix indicatif (FCFA)">{({ inputId }) => <TextInput id={inputId} inputMode="numeric" required value={form.price} onChange={(e) => set('price', Number(e.target.value.replace(/\D/g, '')))} />}</Field>
          {form.kind === 'RENTAL' && (
            <Field label="Période de location">{({ inputId }) => <SelectInput id={inputId} required value={form.rental_period} onChange={(e) => set('rental_period', e.target.value)}><option value="">Choisir…</option>{PERIODS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</SelectInput>}</Field>
          )}
          <Field label="Région" optional>
            {({ inputId }) => (
              <SelectInput id={inputId} value={form.location ?? ''} onChange={(e) => set('location', e.target.value ? Number(e.target.value) : null)}>
                <option value="">Non précisée</option>
                {regions.data?.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
              </SelectInput>
            )}
          </Field>
          <Field label="Quartier ou précisions" optional>{({ inputId }) => <TextInput id={inputId} maxLength={120} value={form.locality_details} onChange={(e) => set('locality_details', e.target.value)} />}</Field>
        </div>
        <Field label="Photo" optional hint="JPG, PNG ou WebP ; elle est redimensionnée et nettoyée.">
          {({ inputId }) => <input id={inputId} type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => set('photo', e.target.files?.[0] ?? null)} />}
        </Field>
        {save.isError && <FormAlert tone="error">{errorMessage(save.error)}</FormAlert>}
        <div className="flex gap-2">
          <Button type="submit" disabled={save.isPending}>Enregistrer</Button>
          <ButtonLink to="/mes-annonces" variant="secondary">Annuler</ButtonLink>
        </div>
      </form>
    </Container>
  )
}

export function MyListingsPage() {
  const queryClient = useQueryClient()
  const mine = useQuery({ queryKey: ['marketplace', 'mine'], queryFn: marketplaceApi.mine })
  const act = useMutation({
    mutationFn: ({ id, action }: { id: string; action: 'publish' | 'close' }) => marketplaceApi.action(id, action),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['marketplace'] }),
  })
  return (
    <Container className="space-y-4 py-8">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-2xl font-bold text-primary-900">Mes annonces</h1>
        <ButtonLink to="/marketplace/nouvelle">Publier une annonce</ButtonLink>
      </div>
      {act.isError && <FormAlert tone="error">{errorMessage(act.error)}</FormAlert>}
      {mine.isPending && <LoadingState />}
      {mine.isError && <ErrorState error={mine.error} onRetry={() => mine.refetch()} />}
      {mine.data?.count === 0 && <EmptyState icon={Package} title="Aucune annonce">Vos annonces apparaîtront ici.</EmptyState>}
      <ul className="space-y-3">
        {mine.data?.results.map((l) => (
          <li key={l.id}>
            <Card className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <Link to={`/marketplace/${l.id}`} className="font-semibold text-primary-900 hover:underline">{l.title}</Link>
                <p className="text-sm text-muted">{l.kind_label} · {priceLabel(l)}</p>
                {l.status_note && <p className="text-sm text-danger">{l.status_note}</p>}
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone={l.status === 'PUBLISHED' ? 'success' : l.status === 'SUSPENDED' ? 'danger' : 'neutral'}>{l.status_label}</Badge>
                {l.status !== 'CLOSED' && <ButtonLink to={`/marketplace/${l.id}/modifier`} variant="secondary">Modifier</ButtonLink>}
                {(l.status === 'DRAFT' || l.status === 'CLOSED') && <Button onClick={() => act.mutate({ id: l.id, action: 'publish' })} disabled={act.isPending}>Publier</Button>}
                {(l.status === 'PUBLISHED' || l.status === 'DRAFT') && <Button variant="secondary" onClick={() => act.mutate({ id: l.id, action: 'close' })} disabled={act.isPending}>Clôturer</Button>}
              </div>
            </Card>
          </li>
        ))}
      </ul>
    </Container>
  )
}

function ReservationRow({ item, role }: { item: Reservation; role: 'renter' | 'owner' }) {
  const queryClient = useQueryClient()
  const decide = useMutation({
    mutationFn: (action: 'accept' | 'decline' | 'cancel') => marketplaceApi.decide(item.id, action),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['marketplace', 'reservations'] }),
  })
  const open = item.status === 'PENDING'
  return (
    <li>
      <Card className="space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Link to={`/marketplace/${item.listing}`} className="font-semibold text-primary-900 hover:underline">{item.listing_title}</Link>
          <Badge tone={item.status === 'ACCEPTED' ? 'success' : item.status === 'PENDING' ? 'warning' : 'neutral'}>{item.status_label}</Badge>
        </div>
        <p className="text-sm text-muted">Du {formatDate(item.start_date)} au {formatDate(item.end_date)} · {role === 'owner' ? `Demandeur : ${item.renter_name}` : `Propriétaire : ${item.listing_owner}`}</p>
        {item.message && <p className="text-sm">{item.message}</p>}
        {decide.isError && <FormAlert tone="error">{errorMessage(decide.error)}</FormAlert>}
        <div className="flex gap-2">
          {role === 'owner' && open && (<><Button onClick={() => decide.mutate('accept')} disabled={decide.isPending}>Accepter</Button><Button variant="secondary" onClick={() => decide.mutate('decline')} disabled={decide.isPending}>Refuser</Button></>)}
          {role === 'renter' && (open || item.status === 'ACCEPTED') && <Button variant="secondary" onClick={() => decide.mutate('cancel')} disabled={decide.isPending}>Annuler</Button>}
        </div>
      </Card>
    </li>
  )
}

export function MyReservationsPage() {
  const [tab, setTab] = useState<'renter' | 'owner'>('renter')
  const list = useQuery({ queryKey: ['marketplace', 'reservations', tab], queryFn: () => marketplaceApi.reservations(tab) })
  return (
    <Container className="max-w-3xl space-y-4 py-8">
      <h1 className="text-2xl font-bold text-primary-900">Mes réservations</h1>
      <div role="tablist" aria-label="Type de réservations" className="flex gap-2">
        {([['renter', 'Mes demandes'], ['owner', 'Demandes reçues']] as const).map(([value, label]) => (
          <Button key={value} role="tab" aria-selected={tab === value} variant={tab === value ? 'primary' : 'secondary'} onClick={() => setTab(value)}>{label}</Button>
        ))}
      </div>
      {list.isPending && <LoadingState />}
      {list.isError && <ErrorState error={list.error} onRetry={() => list.refetch()} />}
      {list.data?.count === 0 && <EmptyState icon={CalendarDays} title="Aucune réservation">Les réservations de location apparaîtront ici.</EmptyState>}
      <ul className="space-y-3">{list.data?.results.map((r) => <ReservationRow key={r.id} item={r} role={tab} />)}</ul>
    </Container>
  )
}
