/** Messagerie interne (REST + interrogation régulière) et notifications. */
import { useQuery } from '@tanstack/react-query'
import { apiClient } from '../../services/api'
import type {
  AppNotification,
  ChatMessage,
  ConversationSummary,
  NotificationPreferences,
  Page,
} from '../../types/services'

/** Intervalle d'actualisation : le temps réel (WebSocket) n'est pas déployé. */
export const POLL_MS = 8_000
export const COUNTER_POLL_MS = 30_000

export type MessagePage = { results: ChatMessage[]; has_more: boolean }

export const messagingApi = {
  conversations: (page = 1) =>
    apiClient.get<Page<ConversationSummary>>('/conversations/', { params: { page } }).then((r) => r.data),
  conversation: (id: string) => apiClient.get<ConversationSummary>(`/conversations/${id}/`).then((r) => r.data),
  start: (request: string, proposal?: string) =>
    apiClient
      .post<ConversationSummary>('/conversations/', { request, ...(proposal ? { proposal } : {}) })
      .then((r) => r.data),
  messages: (id: string, params: { after?: string; before?: string; limit?: number } = {}) =>
    apiClient.get<MessagePage>(`/conversations/${id}/messages/`, { params }).then((r) => r.data),
  send: (id: string, body: string, files: File[] = []) => {
    if (files.length === 0) {
      return apiClient.post<ChatMessage>(`/conversations/${id}/messages/`, { body }).then((r) => r.data)
    }
    const data = new FormData()
    data.append('body', body)
    files.forEach((file) => data.append('files', file))
    return apiClient.post<ChatMessage>(`/conversations/${id}/messages/`, data).then((r) => r.data)
  },
  sendAudio: (id: string, audio: Blob, filename: string) => {
    const data = new FormData()
    data.append('audio', audio, filename)
    return apiClient.post<ChatMessage>(`/conversations/${id}/audio/`, data).then((r) => r.data)
  },
  markRead: (id: string) => apiClient.post(`/conversations/${id}/read/`).then(() => undefined),
  report: (id: string, payload: { reason: string; details: string }) =>
    apiClient.post(`/conversations/${id}/report/`, payload).then(() => undefined),
  block: (user: string) => apiClient.post('/blocks/', { user }).then(() => undefined),
  unblock: (user: string) => apiClient.delete(`/blocks/${user}/`).then(() => undefined),
  unreadCount: () => apiClient.get<{ count: number }>('/messages/unread-count/').then((r) => r.data.count),
}

export const notificationsApi = {
  list: (params: { page?: number; unread?: boolean } = {}) =>
    apiClient
      .get<Page<AppNotification>>('/notifications/', {
        params: { page: params.page ?? 1, ...(params.unread ? { unread: true } : {}) },
      })
      .then((r) => r.data),
  unreadCount: () => apiClient.get<{ count: number }>('/notifications/unread-count/').then((r) => r.data.count),
  markRead: (id: number) => apiClient.post<AppNotification>(`/notifications/${id}/read/`).then((r) => r.data),
  markAllRead: () => apiClient.post<{ updated: number }>('/notifications/read-all/').then((r) => r.data),
  preferences: () => apiClient.get<NotificationPreferences>('/notifications/preferences/').then((r) => r.data),
  updatePreference: (payload: { type: string; in_app?: boolean; sms?: boolean; email?: boolean }) =>
    apiClient.put<NotificationPreferences>('/notifications/preferences/', payload).then((r) => r.data),
}

/** Compteurs de l'en-tête : actualisés régulièrement tant que l'utilisateur est connecté. */
export const useUnreadMessages = (enabled: boolean) =>
  useQuery({
    queryKey: ['unread', 'messages'],
    queryFn: messagingApi.unreadCount,
    enabled,
    refetchInterval: COUNTER_POLL_MS,
    retry: false,
  })

export const useUnreadNotifications = (enabled: boolean) =>
  useQuery({
    queryKey: ['unread', 'notifications'],
    queryFn: notificationsApi.unreadCount,
    enabled,
    refetchInterval: COUNTER_POLL_MS,
    retry: false,
  })
