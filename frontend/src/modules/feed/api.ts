/** API du fil (/api/v1/feed/…). Les règles (visibilité, durée des vidéos, droits) sont appliquées par le serveur. */
import { useQueryClient, type InfiniteData, type QueryClient } from '@tanstack/react-query'
import { apiClient } from '../../services/api'
import type { Artist, FeedPost, Page, PostComment } from '../../types/phase10'

export type FeedFilters = {
  category?: string
  region?: string
  author?: string
  q?: string
  sort?: string
  type?: string
  following?: string
}

function clean(params: Record<string, string | number | undefined>) {
  return Object.fromEntries(Object.entries(params).filter(([, value]) => value !== undefined && value !== ''))
}

export const feedApi = {
  list: (filters: FeedFilters, page: number) =>
    apiClient.get<Page<FeedPost>>('/feed/', { params: clean({ ...filters, page }) }).then((r) => r.data),
  get: (id: string) => apiClient.get<FeedPost>(`/feed/posts/${id}/`).then((r) => r.data),
  mine: (page = 1) => apiClient.get<Page<FeedPost>>('/feed/mine/', { params: { page } }).then((r) => r.data),
  saved: (page = 1) => apiClient.get<Page<FeedPost>>('/feed/saved/', { params: { page } }).then((r) => r.data),
  create: (form: FormData) =>
    apiClient.post<FeedPost>('/feed/posts/', form, { timeout: 120_000 }).then((r) => r.data),
  remove: (id: string) => apiClient.delete(`/feed/posts/${id}/delete/`).then(() => undefined),
  toggle: (id: string, kind: 'like' | 'save', on: boolean) =>
    (on ? apiClient.post<FeedPost>(`/feed/posts/${id}/${kind}/`) : apiClient.delete<FeedPost>(`/feed/posts/${id}/${kind}/`)).then(
      (r) => r.data,
    ),
  comments: (id: string) => apiClient.get<Page<PostComment>>(`/feed/posts/${id}/comments/`).then((r) => r.data),
  addComment: (id: string, body: string) =>
    apiClient.post<PostComment>(`/feed/posts/${id}/comments/`, { body }).then((r) => r.data),
  removeComment: (id: string) => apiClient.delete(`/feed/comments/${id}/`).then(() => undefined),
  artist: (slug: string) => apiClient.get<Artist>(`/feed/artists/${slug}/`).then((r) => r.data),
  follow: (slug: string, on: boolean) =>
    (on ? apiClient.post<Artist>(`/feed/artists/${slug}/follow/`) : apiClient.delete<Artist>(`/feed/artists/${slug}/follow/`)).then(
      (r) => r.data,
    ),
  contact: (id: string) =>
    apiClient.post<{ conversation: string }>(`/feed/posts/${id}/contact/`).then((r) => r.data.conversation),
}

/** Remplace une publication dans tous les caches du fil (listes infinies, listes simples, page d'une publication). */
export function patchPost(queryClient: QueryClient, updated: FeedPost) {
  const swap = (post: FeedPost) => (post.id === updated.id ? updated : post)
  queryClient.setQueriesData<InfiniteData<Page<FeedPost>>>({ queryKey: ['feed', 'list'] }, (data) =>
    data ? { ...data, pages: data.pages.map((page) => ({ ...page, results: page.results.map(swap) })) } : data,
  )
  queryClient.setQueriesData<Page<FeedPost>>({ queryKey: ['feed', 'page'] }, (data) =>
    data ? { ...data, results: data.results.map(swap) } : data,
  )
  queryClient.setQueryData(['feed', 'post', updated.id], updated)
}

export function useRefreshFeed() {
  const queryClient = useQueryClient()
  return () => queryClient.invalidateQueries({ queryKey: ['feed'] })
}

/** Après « Suivre » : toutes les publications de cet artisan et son en-tête de profil sont mis à jour. */
export function patchArtist(queryClient: QueryClient, artist: Artist) {
  const swap = (post: FeedPost) =>
    post.author.slug === artist.slug ? { ...post, author: { ...post.author, followed: artist.is_followed } } : post
  queryClient.setQueriesData<InfiniteData<Page<FeedPost>>>({ queryKey: ['feed', 'list'] }, (data) =>
    data ? { ...data, pages: data.pages.map((page) => ({ ...page, results: page.results.map(swap) })) } : data,
  )
  queryClient.setQueriesData<FeedPost>({ queryKey: ['feed', 'post'] }, (post) => (post ? swap(post) : post))
  queryClient.setQueryData(['feed', 'artist', artist.slug], artist)
}
