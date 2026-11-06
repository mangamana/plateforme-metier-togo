import { Hammer } from 'lucide-react'
import { useState } from 'react'
import { EmptyState, ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Pagination } from '../../../components/common/Pagination'
import { RequestStatusBadge } from '../../../components/common/StatusBadge'
import { ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { paths } from '../../../routes/paths'
import { formatXof } from '../../../utils/format'
import { useProposals } from '../api'
import { ProGate } from '../components/ClientGate'
import { links } from '../links'

/** Prestations obtenues : propositions acceptées, avec l'avancement de la demande liée. */
export function MyJobsPage() {
  return (
    <ProGate>
      <Jobs />
    </ProGate>
  )
}

function Jobs() {
  const [page, setPage] = useState(1)
  const jobs = useProposals({ scope: 'sent', status: 'ACCEPTED', page })

  return (
    <Container className="max-w-4xl space-y-6 py-8">
      <div>
        <p className="text-sm font-medium text-accent-700">Espace professionnel</p>
        <h1 className="text-2xl font-bold text-primary-900">Mes prestations</h1>
        <p className="mt-1 text-sm text-muted">Les demandes pour lesquelles un client a retenu votre proposition.</p>
      </div>

      {jobs.isPending && <LoadingState label="Chargement de vos prestations…" />}
      {jobs.isError && <ErrorState error={jobs.error} onRetry={() => jobs.refetch()} />}
      {jobs.data && jobs.data.count === 0 && (
        <EmptyState
          icon={Hammer}
          title="Aucune prestation pour le moment"
          action={<ButtonLink to={paths.availableRequests}>Voir les demandes disponibles</ButtonLink>}
        >
          Dès qu’un client accepte votre proposition, la prestation apparaît ici.
        </EmptyState>
      )}
      {jobs.data && jobs.data.count > 0 && (
        <>
          <ul className="space-y-3">
            {jobs.data.results.map((job) => (
              <li key={job.id}>
                <Card className="flex flex-wrap items-center justify-between gap-3">
                  <div className="space-y-1">
                    <h2 className="font-semibold text-primary-900">{job.request.title}</h2>
                    <p className="text-sm text-muted">Montant convenu : {formatXof(job.amount)}</p>
                    <RequestStatusBadge status={job.request.status} />
                  </div>
                  <ButtonLink to={links.availableRequest(job.request.id)} variant="secondary">
                    Gérer la prestation
                  </ButtonLink>
                </Card>
              </li>
            ))}
          </ul>
          <Pagination page={page} count={jobs.data.count} onChange={setPage} />
        </>
      )}
    </Container>
  )
}
