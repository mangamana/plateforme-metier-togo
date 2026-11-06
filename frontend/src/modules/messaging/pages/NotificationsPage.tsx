import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Bell, CheckCheck } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router'
import { EmptyState, ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { errorMessage } from '../../../utils/errors'
import { Pagination } from '../../../components/common/Pagination'
import { Button } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { FormAlert } from '../../../components/ui/Form'
import type { AppNotification } from '../../../types/services'
import { cn } from '../../../utils/cn'
import { formatRelative } from '../../services/labels'
import { COUNTER_POLL_MS, notificationsApi } from '../api'

export function NotificationsPage() {
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const [page, setPage] = useState(1)
  const [onlyUnread, setOnlyUnread] = useState(false)
  const list = useQuery({
    queryKey: ['notifications', page, onlyUnread],
    queryFn: () => notificationsApi.list({ page, unread: onlyUnread }),
    refetchInterval: COUNTER_POLL_MS,
  })

  const refresh = () => Promise.all([
    queryClient.invalidateQueries({ queryKey: ['notifications'] }),
    queryClient.invalidateQueries({ queryKey: ['unread', 'notifications'] }),
  ])
  const markRead = useMutation({ mutationFn: (id: number) => notificationsApi.markRead(id), onSuccess: refresh })
  const markAll = useMutation({ mutationFn: notificationsApi.markAllRead, onSuccess: refresh })

  const open = (notification: AppNotification) => {
    if (!notification.is_read) markRead.mutate(notification.id)
    // Redirection vers la cible de la notification (chemin interne uniquement).
    if (notification.target_url.startsWith('/')) navigate(notification.target_url)
  }

  return (
    <Container className="max-w-3xl space-y-6 py-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold text-primary-900">Notifications</h1>
        <div className="flex flex-wrap gap-2">
          <Button
            variant="secondary"
            aria-pressed={onlyUnread}
            onClick={() => {
              setOnlyUnread(!onlyUnread)
              setPage(1)
            }}
          >
            {onlyUnread ? 'Voir toutes' : 'Non lues seulement'}
          </Button>
          <Button variant="secondary" disabled={markAll.isPending} onClick={() => markAll.mutate()}>
            <CheckCheck aria-hidden="true" className="size-4" />
            Tout marquer comme lu
          </Button>
        </div>
      </div>

      {(markRead.error || markAll.error) && <FormAlert tone="error">{errorMessage(markRead.error ?? markAll.error)}</FormAlert>}
      {list.isPending && <LoadingState label="Chargement des notifications…" />}
      {list.isError && <ErrorState error={list.error} onRetry={() => list.refetch()} />}
      {list.data && list.data.count === 0 && (
        <EmptyState icon={Bell} title={onlyUnread ? 'Aucune notification non lue' : 'Aucune notification'}>
          Vous serez prévenu ici des nouvelles propositions, messages, avis et changements de statut.
        </EmptyState>
      )}
      {list.data && list.data.count > 0 && (
        <>
          <ul className="divide-y divide-line overflow-hidden rounded-2xl border border-line bg-white">
            {list.data.results.map((notification) => (
              <li key={notification.id}>
                <button
                  type="button"
                  onClick={() => open(notification)}
                  className={cn(
                    'flex w-full items-start gap-3 px-4 py-3 text-left hover:bg-sand-50 focus-visible:bg-sand-50',
                    !notification.is_read && 'bg-primary-50/60',
                  )}
                >
                  <span
                    aria-hidden="true"
                    className={cn('mt-2 size-2.5 shrink-0 rounded-full', notification.is_read ? 'bg-transparent' : 'bg-accent-500')}
                  />
                  <span className="min-w-0 flex-1">
                    <span className="flex items-center justify-between gap-2">
                      <span className={cn(notification.is_read ? 'font-medium' : 'font-bold')}>
                        {notification.title}
                        {!notification.is_read && <span className="sr-only"> (non lue)</span>}
                      </span>
                      <time className="shrink-0 text-xs text-muted" dateTime={notification.updated_at}>
                        {formatRelative(notification.updated_at)}
                      </time>
                    </span>
                    {notification.body && <span className="block text-sm text-muted">{notification.body}</span>}
                    <span className="mt-1 block text-xs text-muted">{notification.type_label}</span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
          <Pagination page={page} count={list.data.count} onChange={setPage} />
        </>
      )}

      <Preferences />
    </Container>
  )
}

function Preferences() {
  const queryClient = useQueryClient()
  const preferences = useQuery({ queryKey: ['notification-preferences'], queryFn: notificationsApi.preferences })
  const update = useMutation({
    mutationFn: notificationsApi.updatePreference,
    onSuccess: (data) => queryClient.setQueryData(['notification-preferences'], data),
  })

  return (
    <Card className="space-y-3">
      <h2 className="text-lg font-semibold text-primary-900">Préférences de notification</h2>
      {preferences.isPending && <p className="text-sm text-muted">Chargement…</p>}
      {preferences.isError && <ErrorState error={preferences.error} onRetry={() => preferences.refetch()} />}
      {preferences.data && (
        <>
          {!preferences.data.channels_available.sms && !preferences.data.channels_available.email && (
            <p className="text-sm text-muted">
              Les notifications sont pour l’instant disponibles dans l’application uniquement : l’envoi par SMS et par
              e-mail sera proposé lorsqu’un fournisseur sera configuré.
            </p>
          )}
          <ul className="divide-y divide-line">
            {preferences.data.preferences.map((preference) => (
              <li key={preference.type} className="flex items-center justify-between gap-3 py-2">
                <span className="text-sm">{preference.label}</span>
                <label className="flex min-h-11 cursor-pointer items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    className="size-5 accent-primary-700"
                    checked={preference.in_app}
                    disabled={update.isPending}
                    onChange={(event) => update.mutate({ type: preference.type, in_app: event.target.checked })}
                  />
                  <span>Dans l’application</span>
                </label>
              </li>
            ))}
          </ul>
        </>
      )}
      {update.isError && <FormAlert tone="error">{errorMessage(update.error)}</FormAlert>}
    </Card>
  )
}
