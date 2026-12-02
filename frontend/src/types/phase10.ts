/** Types de l'API du fil de réalisations (backend apps/feed). */
import type { Page } from './services'

export type { Page }

export type PostMedia = {
  id: string
  media_type: 'IMAGE' | 'VIDEO'
  url: string | null
  thumbnail_url: string | null
  width: number | null
  height: number | null
}

export type PostStatus = 'PUBLISHED' | 'PRIVATE' | 'SUSPENDED'

export type FeedPost = {
  id: string
  title: string
  caption: string
  author: { slug: string; name: string; title: string; photo_url: string | null; region: string; followed: boolean }
  profession: { id: number; name: string } | null
  location_label: string
  media: PostMedia[]
  likes_count: number
  saves_count: number
  comments_count: number
  liked: boolean
  saved: boolean
  is_mine: boolean
  status: PostStatus
  created_at: string
}

export type PostComment = {
  id: string
  body: string
  created_at: string
  author_name: string
  is_author: boolean
  can_delete: boolean
}

export type Artist = {
  slug: string
  name: string
  title: string
  bio: string
  photo_url: string | null
  region: string
  whatsapp: string
  followers: number
  following: number
  likes: number
  posts_count: number
  is_followed: boolean
  is_me: boolean
}
