import { useQuery } from '@tanstack/react-query'
import { GraduationCap, SlidersHorizontal } from 'lucide-react'
import { useState } from 'react'
import { useSearchParams } from 'react-router'
import { EmptyState, ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Pagination } from '../../../components/common/Pagination'
import { Button } from '../../../components/ui/Button'
import { Container } from '../../../components/ui/Container'
import { Checkbox, Field, SelectInput, TextInput } from '../../../components/ui/Form'
import { useDebouncedValue } from '../../../hooks/useDebouncedValue'
import { useRegions } from '../../referentials/api'
import { trainingApi, useTrainingCategories } from '../api'
import { TrainingCard } from '../components/TrainingCard'
import { LEVELS, MODALITIES, SORTS, TRAINING_TYPES } from '../labels'

const FILTERS = ['q', 'category', 'level', 'modality', 'training_type', 'region', 'free', 'price_max', 'start_after', 'ordering'] as const

/** Catalogue public : filtres combinables, conservés dans l'adresse de la page (lien partageable). */
export function CatalogPage() {
  const [params, setParams] = useSearchParams()
  const [open, setOpen] = useState(false)
  const [text, setText] = useState(params.get('q') ?? '')
  const debouncedText = useDebouncedValue(text)
  const categories = useTrainingCategories()
  const regions = useRegions()

  const value = (name: string) => params.get(name) ?? ''
  const page = Number(params.get('page') ?? '1') || 1
  const filters = Object.fromEntries(FILTERS.map((name) => [name, name === 'q' ? debouncedText : value(name)]))
  const results = useQuery({
    queryKey: ['training', 'catalog', filters, page],
    queryFn: () => trainingApi.catalog({ ...filters, page }),
  })

  const update = (name: string, next: string) => {
    const copy = new URLSearchParams(params)
    if (next) copy.set(name, next)
    else copy.delete(name)
    copy.delete('page')
    setParams(copy, { replace: true })
  }
  const active = FILTERS.filter((name) => name !== 'q' && name !== 'ordering' && value(name)).length

  return (
    <Container className="space-y-6 py-8">
      <div>
        <p className="text-sm font-medium text-accent-700">Apprendre</p>
        <h1 className="text-2xl font-bold text-primary-900">Formations</h1>
        <p className="mt-1 text-sm text-muted">Formations proposées par des artisans, des formateurs et des centres du Togo.</p>
      </div>

      <form role="search" aria-label="Rechercher une formation" className="space-y-3" onSubmit={(event) => event.preventDefault()}>
        <div className="flex gap-2">
          <div className="flex-1">
            <Field label="Rechercher">
              {({ inputId }) => (
                <TextInput
                  id={inputId}
                  type="search"
                  value={text}
                  placeholder="Métier, compétence, formateur, centre…"
                  onChange={(event) => setText(event.target.value)}
                  onBlur={() => update('q', text.trim())}
                />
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
                  {categories.data?.map((category) => (
                    <option key={category.id} value={category.id}>
                      {category.name} ({category.open_trainings})
                    </option>
                  ))}
                </SelectInput>
              )}
            </Field>
            <Field label="Niveau">
              {({ inputId }) => (
                <SelectInput id={inputId} value={value('level')} onChange={(e) => update('level', e.target.value)}>
                  <option value="">Tous</option>
                  {LEVELS.map((level) => (
                    <option key={level.value} value={level.value}>
                      {level.label}
                    </option>
                  ))}
                </SelectInput>
              )}
            </Field>
            <Field label="Modalité">
              {({ inputId }) => (
                <SelectInput id={inputId} value={value('modality')} onChange={(e) => update('modality', e.target.value)}>
                  <option value="">Toutes</option>
                  {MODALITIES.map((item) => (
                    <option key={item.value} value={item.value}>
                      {item.label}
                    </option>
                  ))}
                </SelectInput>
              )}
            </Field>
            <Field label="Type de formation">
              {({ inputId }) => (
                <SelectInput id={inputId} value={value('training_type')} onChange={(e) => update('training_type', e.target.value)}>
                  <option value="">Tous</option>
                  {TRAINING_TYPES.map((item) => (
                    <option key={item.value} value={item.value}>
                      {item.label}
                    </option>
                  ))}
                </SelectInput>
              )}
            </Field>
            <Field label="Région">
              {({ inputId }) => (
                <SelectInput id={inputId} value={value('region')} onChange={(e) => update('region', e.target.value)}>
                  <option value="">Toutes</option>
                  {regions.data?.map((region) => (
                    <option key={region.id} value={region.id}>
                      {region.name}
                    </option>
                  ))}
                </SelectInput>
              )}
            </Field>
            <Field label="Prix maximum (FCFA)">
              {({ inputId }) => (
                <TextInput
                  id={inputId}
                  inputMode="numeric"
                  value={value('price_max')}
                  onChange={(e) => update('price_max', e.target.value.replace(/\D/g, ''))}
                />
              )}
            </Field>
            <Field label="Début à partir du">
              {({ inputId }) => <TextInput id={inputId} type="date" value={value('start_after')} onChange={(e) => update('start_after', e.target.value)} />}
            </Field>
            <div className="flex flex-col justify-end gap-1">
              <Checkbox label="Formations gratuites" checked={value('free') === 'true'} onChange={(e) => update('free', e.target.checked ? 'true' : '')} />
              <Button
                variant="ghost"
                onClick={() => {
                  setText('')
                  setParams({}, { replace: true })
                }}
              >
                Réinitialiser
              </Button>
            </div>
          </div>
        )}

        <div className="max-w-xs">
          <Field label="Trier par">
            {({ inputId }) => (
              <SelectInput id={inputId} value={value('ordering') || 'relevance'} onChange={(e) => update('ordering', e.target.value)}>
                {SORTS.map((sort) => (
                  <option key={sort.value} value={sort.value}>
                    {sort.label}
                  </option>
                ))}
              </SelectInput>
            )}
          </Field>
        </div>
      </form>

      {results.isPending && <LoadingState label="Recherche des formations…" />}
      {results.isError && <ErrorState error={results.error} onRetry={() => results.refetch()} />}
      {results.data && results.data.count === 0 && (
        <EmptyState icon={GraduationCap} title="Aucune formation ne correspond">
          Modifiez ou réinitialisez les filtres. De nouvelles formations sont publiées régulièrement.
        </EmptyState>
      )}
      {results.data && results.data.count > 0 && (
        <>
          <p role="status" className="text-sm text-muted">
            {results.data.count} formation{results.data.count > 1 ? 's' : ''}
          </p>
          <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {results.data.results.map((training) => (
              <li key={training.id}>
                <TrainingCard training={training} />
              </li>
            ))}
          </ul>
          <Pagination
            page={page}
            count={results.data.count}
            onChange={(next) => {
              const copy = new URLSearchParams(params)
              copy.set('page', String(next))
              setParams(copy)
            }}
          />
        </>
      )}
    </Container>
  )
}
