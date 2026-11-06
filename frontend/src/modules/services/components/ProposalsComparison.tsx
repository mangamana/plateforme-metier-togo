import { useMemo, useState } from 'react'
import { Link } from 'react-router'
import { ReputationLine } from '../../../components/common/Rating'
import { Field, SelectInput } from '../../../components/ui/Form'
import type { Proposal } from '../../../types/services'
import { formatDate, formatXof } from '../../../utils/format'
import { links } from '../links'

type SortKey = 'amount' | 'delay' | 'rating'

const SORTERS: Record<SortKey, (a: Proposal, b: Proposal) => number> = {
  amount: (a, b) => a.amount - b.amount,
  delay: (a, b) => a.delay_days - b.delay_days,
  rating: (a, b) => (b.professional.reputation.average ?? -1) - (a.professional.reputation.average ?? -1),
}

function sortProposals(proposals: Proposal[], key: SortKey): Proposal[] {
  return [...proposals].sort(SORTERS[key])
}

/** Tableau comparatif des propositions (prix, délai, disponibilité, réputation, réalisations). */
export function ProposalsComparison({ proposals }: { proposals: Proposal[] }) {
  const [sort, setSort] = useState<SortKey>('amount')
  const sorted = useMemo(() => sortProposals(proposals, sort), [proposals, sort])
  const cheapest = Math.min(...proposals.map((p) => p.amount))

  return (
    <div className="space-y-3">
      <div className="max-w-xs">
        <Field label="Trier par">
          {({ inputId }) => (
            <SelectInput id={inputId} value={sort} onChange={(event) => setSort(event.target.value as SortKey)}>
              <option value="amount">Prix croissant</option>
              <option value="delay">Délai le plus court</option>
              <option value="rating">Meilleure note</option>
            </SelectInput>
          )}
        </Field>
      </div>
      <div className="overflow-x-auto rounded-2xl border border-line bg-white">
        <table className="w-full min-w-[640px] text-left text-sm">
          <caption className="sr-only">Comparaison des propositions reçues</caption>
          <thead className="bg-sand-50 text-xs uppercase text-muted">
            <tr>
              <th scope="col" className="px-3 py-2">Professionnel</th>
              <th scope="col" className="px-3 py-2">Prix</th>
              <th scope="col" className="px-3 py-2">Délai</th>
              <th scope="col" className="px-3 py-2">Disponible</th>
              <th scope="col" className="px-3 py-2">Avis</th>
              <th scope="col" className="px-3 py-2">Réalisations</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {sorted.map((proposal) => (
              <tr key={proposal.id}>
                <th scope="row" className="px-3 py-2 font-medium">
                  <Link to={links.proposalDetail(proposal.id)} className="text-primary-800 hover:underline">
                    {proposal.professional.name}
                  </Link>
                </th>
                <td className="px-3 py-2 font-semibold">
                  {formatXof(proposal.amount)}
                  {proposal.amount === cheapest && proposals.length > 1 && (
                    <span className="ml-1 text-xs font-normal text-success">le moins cher</span>
                  )}
                </td>
                <td className="px-3 py-2">{proposal.delay_days} j</td>
                <td className="px-3 py-2">{proposal.available_from ? formatDate(proposal.available_from) : '—'}</td>
                <td className="px-3 py-2">
                  <ReputationLine reputation={proposal.professional.reputation} />
                </td>
                <td className="px-3 py-2">{proposal.professional.portfolio_count}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
