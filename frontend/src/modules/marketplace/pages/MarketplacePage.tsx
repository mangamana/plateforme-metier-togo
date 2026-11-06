import { useQuery } from '@tanstack/react-query'
import { Package } from 'lucide-react'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { EmptyState, ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Pagination } from '../../../components/common/Pagination'
import { Badge } from '../../../components/ui/Badge'
import { ButtonLink } from '../../../components/ui/Button'
import { Container } from '../../../components/ui/Container'
import { Field, SelectInput, TextInput } from '../../../components/ui/Form'
import { useDebouncedValue } from '../../../hooks/useDebouncedValue'
import { useT } from '../../../i18n/context'
import type { Listing } from '../../../types/phase8'
import { useCategories, useRegions } from '../../referentials/api'
import { marketplaceApi } from '../api'
import { priceLabel } from '../format'

export function ListingCard({ listing }: { listing: Listing }) {
  return (
    <li className="overflow-hidden rounded-2xl border border-line bg-white">
      <Link to={`/marketplace/${listing.id}`} className="block hover:bg-sand-100/50">
        {listing.cover_url ? (
          <img src={listing.cover_url} alt="" loading="lazy" className="h-40 w-full object-cover" />
        ) : (
          <div className="flex h-40 items-center justify-center bg-sand-100 text-muted">
            <Package aria-hidden="true" className="size-10" />
          </div>
        )}
        <div className="space-y-1 p-4">
          <div className="flex flex-wrap gap-1.5">
            <Badge tone={listing.kind === 'RENTAL' ? 'success' : 'neutral'}>{listing.kind_label}</Badge>
            <Badge>{listing.condition_label}</Badge>
          </div>
          <h2 className="font-semibold text-primary-900">{listing.title}</h2>
          <p className="text-sm font-medium text-ink">{priceLabel(listing)}</p>
          <p className="text-xs text-muted">{[listing.category_name, listing.location_label].filter(Boolean).join(' · ')}</p>
        </div>
      </Link>
    </li>
  )
}

/** Catalogue public des annonces : filtres conservés dans l'adresse de la page. */
export function MarketplacePage() {
  const { t } = useT()
  const [params, setParams] = useSearchParams()
  const [text, setText] = useState(params.get('q') ?? '')
  const debounced = useDebouncedValue(text)
  const categories = useCategories()
  const regions = useRegions()
  const value = (name: string) => params.get(name) ?? ''
  const page = Number(params.get('page') ?? '1') || 1
  const filters = {
    q: debounced,
    kind: value('kind'),
    category: value('category'),
    region: value('region'),
    price_max: value('price_max'),
    ordering: value('ordering'),
  }
  const results = useQuery({ queryKey: ['marketplace', 'list', filters, page], queryFn: () => marketplaceApi.list({ ...filters, page }) })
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
          <p className="text-sm font-medium text-accent-700">Entreprendre</p>
          <h1 className="text-2xl font-bold text-primary-900">{t('market.title')}</h1>
          <p className="mt-1 max-w-2xl text-sm text-muted">{t('market.subtitle')}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <ButtonLink to="/marketplace/nouvelle">{t('market.new')}</ButtonLink>
          <ButtonLink to="/mes-annonces" variant="secondary">{t('market.mine')}</ButtonLink>
          <ButtonLink to="/mes-reservations" variant="secondary">{t('market.reservations')}</ButtonLink>
        </div>
      </div>
      <p className="rounded-xl bg-sand-100 px-4 py-2 text-sm text-muted">{t('market.noPayment')}</p>

      <form role="search" aria-label="Rechercher une annonce" className="grid gap-3 rounded-2xl border border-line bg-white p-4 sm:grid-cols-2 lg:grid-cols-5" onSubmit={(e) => e.preventDefault()}>
        <Field label={t('common.search')}>
          {({ inputId }) => <TextInput id={inputId} type="search" value={text} onChange={(e) => setText(e.target.value)} onBlur={() => update('q', text.trim())} placeholder="Machine, outil, véhicule…" />}
        </Field>
        <Field label="Type">
          {({ inputId }) => (
            <SelectInput id={inputId} value={value('kind')} onChange={(e) => update('kind', e.target.value)}>
              <option value="">Vente et location</option><option value="SALE">Vente</option><option value="RENTAL">Location</option>
            </SelectInput>
          )}
        </Field>
        <Field label="Catégorie">
          {({ inputId }) => (
            <SelectInput id={inputId} value={value('category')} onChange={(e) => update('category', e.target.value)}>
              <option value="">Toutes</option>
              {categories.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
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
        <Field label="Trier par">
          {({ inputId }) => (
            <SelectInput id={inputId} value={value('ordering')} onChange={(e) => update('ordering', e.target.value)}>
              <option value="">Plus récentes</option><option value="price">Prix croissant</option><option value="-price">Prix décroissant</option>
            </SelectInput>
          )}
        </Field>
      </form>

      {results.isPending && <LoadingState />}
      {results.isError && <ErrorState error={results.error} onRetry={() => results.refetch()} />}
      {results.data?.count === 0 && <EmptyState icon={Package} title="Aucune annonce ne correspond">Modifiez vos filtres ou publiez la première annonce.</EmptyState>}
      {results.data && results.data.count > 0 && (
        <>
          <p role="status" className="text-sm text-muted">{results.data.count} annonce(s)</p>
          <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{results.data.results.map((l) => <ListingCard key={l.id} listing={l} />)}</ul>
          <Pagination page={page} count={results.data.count} onChange={(next) => { const copy = new URLSearchParams(params); copy.set('page', String(next)); setParams(copy) }} />
        </>
      )}
    </Container>
  )
}
