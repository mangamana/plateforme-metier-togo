import { useQuery } from '@tanstack/react-query'
import { House } from 'lucide-react'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { EmptyState, ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Pagination } from '../../../components/common/Pagination'
import { Badge } from '../../../components/ui/Badge'
import { ButtonLink } from '../../../components/ui/Button'
import { Container } from '../../../components/ui/Container'
import { Field, SelectInput, TextInput } from '../../../components/ui/Form'
import { useDebouncedValue } from '../../../hooks/useDebouncedValue'
import type { Property } from '../../../types/phase9'
import { useRegions } from '../../referentials/api'
import { housingApi } from '../api'
import { priceText } from '../format'

const TYPES = [
  ['HOUSE', 'Maison'], ['APARTMENT', 'Appartement'], ['STUDIO', 'Studio'], ['ROOM', 'Chambre'], ['SHOP', 'Boutique ou local'], ['LAND', 'Terrain'],
]

function PropertyCard({ property }: { property: Property }) {
  return (
    <li className="overflow-hidden rounded-3xl border-2 border-line bg-white">
      <Link to={`/logements/${property.id}`} className="block hover:bg-sand-100/50">
        {property.cover_url ? (
          <img src={property.cover_url} alt="" loading="lazy" className="h-48 w-full object-cover" />
        ) : (
          <div className="flex h-48 items-center justify-center bg-sand-100 text-muted"><House aria-hidden="true" className="size-12" /></div>
        )}
        <div className="space-y-1.5 p-4">
          <div className="flex flex-wrap gap-1.5">
            <Badge tone={property.offer === 'RENT' ? 'success' : 'accent'}>{property.offer_label}</Badge>
            <Badge>{property.type_label}</Badge>
          </div>
          <h2 className="text-lg font-bold text-primary-900">{property.title}</h2>
          <p className="text-xl font-bold text-ink">{priceText(property)}</p>
          <p className="text-base text-muted">
            {[property.bedrooms > 0 ? `${property.bedrooms} chambre${property.bedrooms > 1 ? 's' : ''}` : '', property.neighborhood, property.location_label].filter(Boolean).join(' · ')}
          </p>
        </div>
      </Link>
    </li>
  )
}

/** Catalogue public des logements à louer ou à vendre. */
export function HousingPage() {
  const [params, setParams] = useSearchParams()
  const [text, setText] = useState(params.get('q') ?? '')
  const debounced = useDebouncedValue(text)
  const regions = useRegions()
  const value = (name: string) => params.get(name) ?? ''
  const page = Number(params.get('page') ?? '1') || 1
  const filters = { q: debounced, offer: value('offer'), type: value('type'), region: value('region'), price_max: value('price_max'), ordering: value('ordering') }
  const results = useQuery({ queryKey: ['housing', 'list', filters, page], queryFn: () => housingApi.list({ ...filters, page }) })
  const update = (name: string, next: string) => {
    const copy = new URLSearchParams(params)
    if (next) copy.set(name, next)
    else copy.delete(name)
    copy.delete('page')
    setParams(copy, { replace: true })
  }

  return (
    <Container className="space-y-6 py-8">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-3xl font-bold text-primary-900">Maisons à louer ou à vendre</h1>
          <p className="mt-1 max-w-2xl text-lg text-muted">Choisissez un logement, puis demandez à le visiter.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <ButtonLink to="/logements/nouveau">Publier un logement</ButtonLink>
          <ButtonLink to="/mes-logements" variant="secondary">Mes logements</ButtonLink>
          <ButtonLink to="/mes-visites" variant="secondary">Mes visites</ButtonLink>
        </div>
      </div>

      <form role="search" aria-label="Chercher un logement" className="grid gap-3 rounded-3xl border-2 border-line bg-white p-4 sm:grid-cols-2 lg:grid-cols-3" onSubmit={(e) => e.preventDefault()}>
        <Field label="Je cherche à">
          {({ inputId }) => (
            <SelectInput id={inputId} value={value('offer')} onChange={(e) => update('offer', e.target.value)}>
              <option value="">Louer ou acheter</option><option value="RENT">Louer</option><option value="SALE">Acheter</option>
            </SelectInput>
          )}
        </Field>
        <Field label="Type de logement">
          {({ inputId }) => (
            <SelectInput id={inputId} value={value('type')} onChange={(e) => update('type', e.target.value)}>
              <option value="">Tous</option>
              {TYPES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </SelectInput>
          )}
        </Field>
        <Field label="Région">
          {({ inputId }) => (
            <SelectInput id={inputId} value={value('region')} onChange={(e) => update('region', e.target.value)}>
              <option value="">Toutes</option>
              {regions.data?.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
            </SelectInput>
          )}
        </Field>
        <Field label="Quartier ou mot clé">
          {({ inputId }) => <TextInput id={inputId} type="search" value={text} onChange={(e) => setText(e.target.value)} onBlur={() => update('q', text.trim())} placeholder="Ex. Agoè, Tokoin…" />}
        </Field>
        <Field label="Prix maximum (FCFA)">
          {({ inputId }) => <TextInput id={inputId} inputMode="numeric" value={value('price_max')} onChange={(e) => update('price_max', e.target.value.replace(/\D/g, ''))} />}
        </Field>
        <Field label="Trier par">
          {({ inputId }) => (
            <SelectInput id={inputId} value={value('ordering')} onChange={(e) => update('ordering', e.target.value)}>
              <option value="">Plus récents</option><option value="price">Prix croissant</option><option value="-price">Prix décroissant</option>
            </SelectInput>
          )}
        </Field>
      </form>

      {results.isPending && <LoadingState />}
      {results.isError && <ErrorState error={results.error} onRetry={() => results.refetch()} />}
      {results.data?.count === 0 && <EmptyState icon={House} title="Aucun logement ne correspond">Changez vos choix ou revenez plus tard.</EmptyState>}
      {results.data && results.data.count > 0 && (
        <>
          <p role="status" className="text-base text-muted">{results.data.count} logement(s)</p>
          <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{results.data.results.map((p) => <PropertyCard key={p.id} property={p} />)}</ul>
          <Pagination page={page} count={results.data.count} onChange={(next) => { const copy = new URLSearchParams(params); copy.set('page', String(next)); setParams(copy) }} />
        </>
      )}
    </Container>
  )
}
