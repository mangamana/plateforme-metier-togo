import { useQuery } from '@tanstack/react-query'
import { Briefcase, SlidersHorizontal } from 'lucide-react'
import { useState } from 'react'
import { useSearchParams } from 'react-router'
import { EmptyState, ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Pagination } from '../../../components/common/Pagination'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Container } from '../../../components/ui/Container'
import { Checkbox, Field, SelectInput, TextInput } from '../../../components/ui/Form'
import { useDebouncedValue } from '../../../hooks/useDebouncedValue'
import { paths } from '../../../routes/paths'
import type { OpportunityKind } from '../../../types/jobs'
import { useCategories, useRegions } from '../../referentials/api'
import { jobsApi } from '../api'
import { OfferCard } from '../components/OfferCard'
import { EXPERIENCES, JOB_TYPES, MISSION_TYPES, SORTS, WORK_MODES } from '../labels'

const FILTERS = ['q', 'category', 'opportunity_type', 'work_mode', 'experience', 'region', 'compensation_min', 'published_after', 'remote', 'urgent', 'ordering'] as const

const COPY = {
  JOB: { title: 'Offres d’emploi', subtitle: 'Emplois, stages et apprentissages publiés par des entreprises et des recruteurs.', cta: 'Publier une offre', types: JOB_TYPES, other: { to: paths.missions, label: 'Voir les missions' } },
  MISSION: { title: 'Missions temporaires', subtitle: 'Missions ponctuelles, travail à la journée et prestations proposés par des particuliers, des professionnels et des entreprises.', cta: 'Publier une mission', types: MISSION_TYPES, other: { to: paths.jobs, label: 'Voir les emplois' } },
} as const

/** Catalogue public (emplois ou missions) : filtres combinables conservés dans l'adresse de la page. */
function OpportunityCatalog({ kind }: { kind: OpportunityKind }) {
  const copy = COPY[kind]
  const [params, setParams] = useSearchParams()
  const [open, setOpen] = useState(false)
  const [text, setText] = useState(params.get('q') ?? '')
  const debounced = useDebouncedValue(text)
  const categories = useCategories()
  const regions = useRegions()
  const value = (name: string) => params.get(name) ?? ''
  const page = Number(params.get('page') ?? '1') || 1
  const filters = Object.fromEntries(FILTERS.map((name) => [name, name === 'q' ? debounced : value(name)]))
  const results = useQuery({ queryKey: ['jobs', 'catalog', kind, filters, page], queryFn: () => jobsApi.catalog(kind, { ...filters, page }) })

  const update = (name: string, next: string) => {
    const copyParams = new URLSearchParams(params)
    if (next) copyParams.set(name, next)
    else copyParams.delete(name)
    copyParams.delete('page')
    setParams(copyParams, { replace: true })
  }
  const active = FILTERS.filter((name) => name !== 'q' && name !== 'ordering' && value(name)).length

  return (
    <Container className="space-y-6 py-8">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-sm font-medium text-accent-700">Travailler</p>
          <h1 className="text-2xl font-bold text-primary-900">{copy.title}</h1>
          <p className="mt-1 max-w-2xl text-sm text-muted">{copy.subtitle}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <ButtonLink to={`${paths.recruiterNewOffer}?famille=${kind === 'JOB' ? 'emploi' : 'mission'}`}>{copy.cta}</ButtonLink>
          <ButtonLink to={copy.other.to} variant="secondary">{copy.other.label}</ButtonLink>
        </div>
      </div>

      <form role="search" aria-label="Rechercher" className="space-y-3" onSubmit={(event) => event.preventDefault()}>
        <div className="flex gap-2">
          <div className="flex-1">
            <Field label="Rechercher">
              {({ inputId }) => (
                <TextInput id={inputId} type="search" value={text} placeholder="Métier, compétence, entreprise…" onChange={(e) => setText(e.target.value)} onBlur={() => update('q', text.trim())} />
              )}
            </Field>
          </div>
          <Button variant="secondary" className="mt-6 shrink-0" aria-expanded={open} onClick={() => setOpen(!open)}>
            <SlidersHorizontal aria-hidden="true" className="size-4" />
            Filtres{active > 0 ? ` (${active})` : ''}
          </Button>
        </div>
        {open && (
          <div className="grid gap-3 rounded-2xl border border-line bg-white p-4 sm:grid-cols-2 lg:grid-cols-4">
            <Field label="Catégorie">
              {({ inputId }) => (
                <SelectInput id={inputId} value={value('category')} onChange={(e) => update('category', e.target.value)}>
                  <option value="">Toutes</option>
                  {categories.data?.map((category) => <option key={category.id} value={category.id}>{category.name}</option>)}
                </SelectInput>
              )}
            </Field>
            <Field label="Type">
              {({ inputId }) => (
                <SelectInput id={inputId} value={value('opportunity_type')} onChange={(e) => update('opportunity_type', e.target.value)}>
                  <option value="">Tous</option>
                  {copy.types.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
                </SelectInput>
              )}
            </Field>
            <Field label="Modalité">
              {({ inputId }) => (
                <SelectInput id={inputId} value={value('work_mode')} onChange={(e) => update('work_mode', e.target.value)}>
                  <option value="">Toutes</option>
                  {WORK_MODES.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
                </SelectInput>
              )}
            </Field>
            <Field label="Expérience">
              {({ inputId }) => (
                <SelectInput id={inputId} value={value('experience')} onChange={(e) => update('experience', e.target.value)}>
                  <option value="">Toutes</option>
                  {EXPERIENCES.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
                </SelectInput>
              )}
            </Field>
            <Field label="Région">
              {({ inputId }) => (
                <SelectInput id={inputId} value={value('region')} onChange={(e) => update('region', e.target.value)}>
                  <option value="">Toutes</option>
                  {regions.data?.map((region) => <option key={region.id} value={region.id}>{region.name}</option>)}
                </SelectInput>
              )}
            </Field>
            <Field label="Rémunération minimum (FCFA)">
              {({ inputId }) => <TextInput id={inputId} inputMode="numeric" value={value('compensation_min')} onChange={(e) => update('compensation_min', e.target.value.replace(/\D/g, ''))} />}
            </Field>
            <Field label="Publiée depuis le">
              {({ inputId }) => <TextInput id={inputId} type="date" value={value('published_after')} onChange={(e) => update('published_after', e.target.value)} />}
            </Field>
            <div className="flex flex-col justify-end gap-1">
              <Checkbox label="Travail à distance" checked={value('remote') === 'true'} onChange={(e) => update('remote', e.target.checked ? 'true' : '')} />
              <Checkbox label="Besoins urgents uniquement" checked={value('urgent') === 'true'} onChange={(e) => update('urgent', e.target.checked ? 'true' : '')} />
              <Button variant="ghost" onClick={() => { setText(''); setParams({}, { replace: true }) }}>Réinitialiser</Button>
            </div>
          </div>
        )}
        <div className="max-w-xs">
          <Field label="Trier par">
            {({ inputId }) => (
              <SelectInput id={inputId} value={value('ordering') || 'recent'} onChange={(e) => update('ordering', e.target.value)}>
                {SORTS.map((sort) => <option key={sort.value} value={sort.value}>{sort.label}</option>)}
              </SelectInput>
            )}
          </Field>
        </div>
      </form>

      {results.isPending && <LoadingState label="Recherche en cours…" />}
      {results.isError && <ErrorState error={results.error} onRetry={() => results.refetch()} />}
      {results.data && results.data.count === 0 && (
        <EmptyState icon={Briefcase} title="Aucune opportunité ne correspond">Modifiez ou réinitialisez les filtres. De nouvelles offres sont publiées régulièrement.</EmptyState>
      )}
      {results.data && results.data.count > 0 && (
        <>
          <p role="status" className="text-sm text-muted">{results.data.count} résultat{results.data.count > 1 ? 's' : ''}</p>
          <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {results.data.results.map((offer) => <li key={offer.id}><OfferCard offer={offer} /></li>)}
          </ul>
          <Pagination
            page={page}
            count={results.data.count}
            onChange={(next) => {
              const copyParams = new URLSearchParams(params)
              copyParams.set('page', String(next))
              setParams(copyParams)
            }}
          />
        </>
      )}
    </Container>
  )
}

export const JobsCatalogPage = () => <OpportunityCatalog kind="JOB" />
export const MissionsCatalogPage = () => <OpportunityCatalog kind="MISSION" />
