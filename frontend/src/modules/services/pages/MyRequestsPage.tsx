import { ClipboardList, Plus } from 'lucide-react'
import { useState } from 'react'
import { EmptyState, ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Pagination } from '../../../components/common/Pagination'
import { ButtonLink } from '../../../components/ui/Button'
import { Container } from '../../../components/ui/Container'
import { Field, SelectInput } from '../../../components/ui/Form'
import { paths } from '../../../routes/paths'
import { useClientRequests } from '../api'
import { RequestCard } from '../components/RequestCard'
import { links } from '../links'
import { REQUEST_STATUS_FILTERS } from '../labels'
import { ClientGate } from '../components/ClientGate'

export function MyRequestsPage() {
  return (
    <ClientGate>
      <MyRequests />
    </ClientGate>
  )
}

function MyRequests() {
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const requests = useClientRequests({ status, page })

  return (
    <Container className="space-y-6 py-8">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-sm font-medium text-accent-700">Espace client</p>
          <h1 className="text-2xl font-bold text-primary-900">Mes demandes</h1>
        </div>
        <ButtonLink to={paths.newRequest}>
          <Plus aria-hidden="true" className="size-4" />
          Nouvelle demande
        </ButtonLink>
      </div>

      <div className="max-w-xs">
        <Field label="Filtrer par statut">
          {({ inputId }) => (
            <SelectInput
              id={inputId}
              value={status}
              onChange={(event) => {
                setStatus(event.target.value)
                setPage(1)
              }}
            >
              {REQUEST_STATUS_FILTERS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </SelectInput>
          )}
        </Field>
      </div>

      {requests.isPending && <LoadingState label="Chargement de vos demandes…" />}
      {requests.isError && <ErrorState error={requests.error} onRetry={() => requests.refetch()} />}
      {requests.data && requests.data.count === 0 && (
        <EmptyState
          icon={ClipboardList}
          title={status ? 'Aucune demande avec ce statut' : 'Vous n’avez pas encore de demande'}
          action={
            !status && (
              <ButtonLink to={paths.newRequest}>Décrire mon besoin</ButtonLink>
            )
          }
        >
          {status
            ? 'Changez le filtre pour voir vos autres demandes.'
            : 'Décrivez le service dont vous avez besoin : les professionnels concernés vous enverront leurs propositions.'}
        </EmptyState>
      )}
      {requests.data && requests.data.count > 0 && (
        <>
          <ul className="space-y-3">
            {requests.data.results.map((request) => (
              <li key={request.id} className="relative">
                <RequestCard request={request} to={links.requestDetail(request.id)} />
              </li>
            ))}
          </ul>
          <Pagination page={page} count={requests.data.count} onChange={setPage} />
        </>
      )}
    </Container>
  )
}
