/** API Assistant (/api/v1/ai/…). Aucune clé ni fournisseur côté navigateur : tout passe par le serveur. */
import { apiClient } from '../../services/api'
import type { AiStatus, Recommendations, SearchResults } from '../../types/phase8'

export type ChatTurn = { role: 'user' | 'assistant'; content: string }

export const assistantApi = {
  status: () => apiClient.get<AiStatus>('/ai/status/').then((r) => r.data),
  search: (q: string) => apiClient.get<SearchResults>('/ai/search/', { params: { q } }).then((r) => r.data),
  recommendations: () => apiClient.get<Recommendations>('/ai/recommendations/').then((r) => r.data),
  ask: (message: string, history: ChatTurn[]) =>
    apiClient.post<{ answer: string; sources: SearchResults['results'] }>('/ai/assistant/', { message, history }).then((r) => r.data),
  writingHelp: (kind: string, text: string, instruction = '') =>
    apiClient.post<{ text: string }>('/ai/writing-help/', { kind, text, instruction }).then((r) => r.data.text),
  transcribe: (audio: Blob, filename: string) => {
    const form = new FormData()
    form.append('audio', audio, filename)
    form.append('language', 'fr')
    return apiClient.post<{ text: string }>('/ai/transcribe/', form).then((r) => r.data.text)
  },
}
