import { SearchX } from 'lucide-react'
import { useState } from 'react'
import { EmptyState, ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Pagination } from '../../../components/common/Pagination'
import { Button } from '../../../components/ui/Button'
import { Container } from '../../../components/ui/Container'
import { Checkbox, Field, SelectInput, TextInput } from '../../../components/ui/Form'
import { useDebouncedValue } from '../../../hooks/useDebouncedValue'
import { useCategories, useProfessions, useRegions } from '../../referentials/api'
import { useAvailableRequests } from '../api'
import { ProGate } from '../components/ClientGate'
import { ProposalStatusBadge } from '../../../components/common/StatusBadge'
import { RequestCard } from '../components/RequestCard'
import { URGENCY_OPTIONS } from '../labels'
import { links } from '../links'

const EMPTY = { q: '', category: '', profession: '', region: '', budget_min: '', budget_max: '', urgency: '', matching: false }

export function AvailableRequestsPage() {
  return (
    <ProGate>
      <Available />
    </ProGate>
  )
}

function Available() {
  const [filters, setFilters] = useState(EMPTY)
  const [page, setPage] = useState(1)
  const debounced = useDebouncedValue(filters)
  const categories = useCategories()
  const professions = useProfessions(filters.category ? Number(filters.category) : null)
  const regions = useRegions()
  const requests = useAvailableRequests({ ...debounced, matching: debounced.matching ? 'true' : '', page })

  const update = (patch: Partial<typeof EMPTY>) => {
    setFilters({ ...filters, ...patch })
    setPage(1)
  }

  return (
    <Container className="space-y-6 py-8">
      <div>
        <p className="text-sm font-medium text-accent-700">Espace professionnel</p>
        <h1 className="text-2xl font-bold text-primary-900">Demandes disponibles</h1>
        <p className="mt-1 text-sm text-muted">
          Les coordonnées et l’adresse précise des clients ne sont jamais affichées : elles ne sont communiquées qu’au
          prestataire retenu.
        </p>
      </div>

      <form role="search" aria-label="Filtrer les demandes" className="grid gap-3 rounded-2xl border border-line bg-white p-4 sm:grid-cols-2 lg:grid-cols-4" onSubmit={(e) => e.preventDefault()}>
        <Field label="Mot-clé">
          {({ inputId }) => <TextInput id={inputId} value={filters.q} onChange={(e) => update({ q: e.target.value })} placeholder="Ex. robe, mur, soudure" />}
        </Field>
        <Field label="Catégorie">
          {({ inputId }) => (
            <SelectInput id={inputId} value={filters.category} onChange={(e) => update({ category: e.target.value, profession: '' })}>
              <option value="">Toutes</option>
              {categories.data?.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name}
                </option>
              ))}
            </SelectInput>
          )}
        </Field>
        <Field label="Métier">
          {({ inputId }) => (
            <SelectInput id={inputId} value={filters.profession} disabled={!filters.category} onChange={(e) => update({ profession: e.target.value })}>
              <option value="">Tous</option>
              {professions.data?.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name}
                </option>
              ))}
            </SelectInput>
          )}
        </Field>
        <Field label="Région">
          {({ inputId }) => (
            <SelectInput id={inputId} value={filters.region} onChange={(e) => update({ region: e.target.value })}>
              <option value="">Toutes</option>
              {regions.data?.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name}
                </option>
              ))}
            </SelectInput>
          )}
        </Field>
        <Field label="Budget min. (FCFA)">
          {({ inputId }) => <TextInput id={inputId} inputMode="numeric" value={filters.budget_min} onChange={(e) => update({ budget_min: e.target.value.replace(/\D/g, '') })} />}
        </Field>
        <Field label="Budget max. (FCFA)">
          {({ inputId }) => <TextInput id={inputId} inputMode="numeric" value={filters.budget_max} onChange={(e) => update({ budget_max: e.target.value.replace(/\D/g, '') })} />}
        </Field>
        <Field label="Urgence">
          {({ inputId }) => (
            <SelectInput id={inputId} value={filters.urgency} onChange={(e) => update({ urgency: e.target.value })}>
              <option value="">Toutes</option>
              {URGENCY_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </SelectInput>
          )}
        </Field>
        <div className="flex flex-col justify-end gap-1">
          <Checkbox label="Seulement mon métier" checked={filters.matching} onChange={(e) => update({ matching: e.target.checked })} />
          <Button variant="ghost" onClick={() => { setFilters(EMPTY); setPage(1) }}>
            Réinitialiser
          </Button>
        </div>
      </form>

      {requests.isPending && <LoadingState label="Recherche des demandes…" />}
      {requests.isError && <ErrorState error={requests.error} onRetry={() => requests.refetch()} />}
      {requests.data && requests.data.count === 0 && (
        <EmptyState icon={SearchX} title="Aucune demande ne correspond">
          Modifiez ou réinitialisez les filtres. Vous serez notifié des nouvelles demandes de votre métier.
        </EmptyState>
      )}
      {requests.data && requests.data.count > 0 && (
        <>
          <p className="text-sm text-muted" role="status">
            {requests.data.count} demande{requests.data.count > 1 ? 's' : ''}
          </p>
          <ul className="space-y-3">
            {requests.data.results.map((request) => (
              <li key={request.id} className="relative">
                <RequestCard
                  request={request}
                  to={links.availableRequest(request.id)}
                  footer={
                    request.my_proposal ? (
                      <>
                        <span className="text-sm text-muted">Ma proposition :</span>
                        <ProposalStatusBadge status={request.my_proposal.status} />
                      </>
                    ) : undefined
                  }
                />
              </li>
            ))}
          </ul>
          <Pagination page={page} count={requests.data.count} onChange={setPage} />
        </>
      )}
    </Container>
  )
}
