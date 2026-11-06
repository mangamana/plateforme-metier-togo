import { useQuery } from '@tanstack/react-query'
import { MessagesSquare } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'
import { EmptyState, ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Pagination } from '../../../components/common/Pagination'
import { RequestStatusBadge } from '../../../components/common/StatusBadge'
import { Badge } from '../../../components/ui/Badge'
import { Container } from '../../../components/ui/Container'
import type { RequestStatus } from '../../../types/services'
import { cn } from '../../../utils/cn'
import { formatRelative } from '../../services/labels'
import { links } from '../../services/links'
import { COUNTER_POLL_MS, messagingApi } from '../api'

export function ConversationsPage() {
  const [page, setPage] = useState(1)
  const conversations = useQuery({
    queryKey: ['conversations', page],
    queryFn: () => messagingApi.conversations(page),
    refetchInterval: COUNTER_POLL_MS,
  })

  return (
    <Container className="max-w-3xl space-y-6 py-8">
      <h1 className="text-2xl font-bold text-primary-900">Messages</h1>
      {conversations.isPending && <LoadingState label="Chargement des conversations…" />}
      {conversations.isError && <ErrorState error={conversations.error} onRetry={() => conversations.refetch()} />}
      {conversations.data && conversations.data.count === 0 && (
        <EmptyState icon={MessagesSquare} title="Aucune conversation">
          Vos échanges avec les clients et les professionnels apparaîtront ici. Pour écrire, ouvrez une demande ou une
          proposition.
        </EmptyState>
      )}
      {conversations.data && conversations.data.count > 0 && (
        <>
          <ul className="divide-y divide-line overflow-hidden rounded-2xl border border-line bg-white">
            {conversations.data.results.map((conversation) => (
              <li key={conversation.id}>
                <Link
                  to={links.conversation(conversation.id)}
                  className="flex items-start gap-3 px-4 py-3 hover:bg-sand-50 focus-visible:bg-sand-50"
                >
                  <span
                    aria-hidden="true"
                    className="flex size-11 shrink-0 items-center justify-center rounded-full bg-primary-100 font-semibold text-primary-800"
                  >
                    {conversation.other.name.charAt(0).toUpperCase()}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="flex items-center justify-between gap-2">
                      <span className={cn('truncate', conversation.unread_count > 0 ? 'font-bold' : 'font-medium')}>
                        {conversation.other.name}
                      </span>
                      <time className="shrink-0 text-xs text-muted" dateTime={conversation.last_message_at ?? undefined}>
                        {formatRelative(conversation.last_message_at)}
                      </time>
                    </span>
                    <span className="block truncate text-xs text-muted">{conversation.request.title}</span>
                    <span className="flex items-center justify-between gap-2">
                      <span className={cn('truncate text-sm', conversation.unread_count > 0 ? 'text-ink' : 'text-muted')}>
                        {conversation.last_message
                          ? `${conversation.last_message.is_mine ? 'Vous : ' : ''}${conversation.last_message.preview}`
                          : 'Aucun message'}
                      </span>
                      <span className="flex shrink-0 items-center gap-2">
                        {conversation.request.kind === 'job_application' || conversation.request.kind === 'listing' ? (
                          <Badge>{conversation.request.status_label}</Badge>
                        ) : (
                          <RequestStatusBadge status={conversation.request.status as RequestStatus} />
                        )}
                        {conversation.unread_count > 0 && (
                          <span
                            className="inline-flex min-w-6 items-center justify-center rounded-full bg-accent-500 px-1.5 text-xs font-bold text-ink"
                            aria-label={`${conversation.unread_count} message${conversation.unread_count > 1 ? 's' : ''} non lu${conversation.unread_count > 1 ? 's' : ''}`}
                          >
                            {conversation.unread_count}
                          </span>
                        )}
                      </span>
                    </span>
                  </span>
                </Link>
              </li>
            ))}
          </ul>
          <Pagination page={page} count={conversations.data.count} onChange={setPage} />
        </>
      )}
    </Container>
  )
}
