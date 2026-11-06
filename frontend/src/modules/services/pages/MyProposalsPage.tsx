import { FileText } from 'lucide-react'
import { useState } from 'react'
import { EmptyState, ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Pagination } from '../../../components/common/Pagination'
import { ButtonLink } from '../../../components/ui/Button'
import { Container } from '../../../components/ui/Container'
import { Field, SelectInput } from '../../../components/ui/Form'
import { paths } from '../../../routes/paths'
import { useProposals } from '../api'
import { ProGate } from '../components/ClientGate'
import { ProposalCard } from '../components/ProposalCard'
import { PROPOSAL_STATUS } from '../labels'
import type { ProposalStatus } from '../../../types/services'

export function MyProposalsPage() {
  return (
    <ProGate>
      <MyProposals />
    </ProGate>
  )
}

function MyProposals() {
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const proposals = useProposals({ scope: 'sent', status, page })

  return (
    <Container className="max-w-4xl space-y-6 py-8">
      <div>
        <p className="text-sm font-medium text-accent-700">Espace professionnel</p>
        <h1 className="text-2xl font-bold text-primary-900">Mes propositions</h1>
      </div>
      <div className="max-w-xs">
        <Field label="Statut">
          {({ inputId }) => (
            <SelectInput
              id={inputId}
              value={status}
              onChange={(event) => {
                setStatus(event.target.value)
                setPage(1)
              }}
            >
              <option value="">Toutes</option>
              {(Object.keys(PROPOSAL_STATUS) as ProposalStatus[]).map((value) => (
                <option key={value} value={value}>
                  {PROPOSAL_STATUS[value].label}
                </option>
              ))}
            </SelectInput>
          )}
        </Field>
      </div>

      {proposals.isPending && <LoadingState label="Chargement de vos propositions…" />}
      {proposals.isError && <ErrorState error={proposals.error} onRetry={() => proposals.refetch()} />}
      {proposals.data && proposals.data.count === 0 && (
        <EmptyState
          icon={FileText}
          title="Aucune proposition"
          action={<ButtonLink to={paths.availableRequests}>Voir les demandes disponibles</ButtonLink>}
        >
          Répondez aux demandes de clients pour suivre ici l’état de vos propositions.
        </EmptyState>
      )}
      {proposals.data && proposals.data.count > 0 && (
        <>
          <ul className="space-y-3">
            {proposals.data.results.map((proposal) => (
              <li key={proposal.id}>
                <ProposalCard proposal={proposal} showRequest />
              </li>
            ))}
          </ul>
          <Pagination page={page} count={proposals.data.count} onChange={setPage} />
        </>
      )}
    </Container>
  )
}
