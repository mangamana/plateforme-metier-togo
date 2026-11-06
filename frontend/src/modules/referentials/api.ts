/**
 * Référentiels servis par l'API (métiers, compétences, langues, localités).
 * Rien n'est codé en dur dans les composants : l'administration les gère sans changer le code.
 */
import { useQuery } from '@tanstack/react-query'
import { apiClient } from '../../services/api'
import type { Category, Id, Language, Location, Profession, Skill, Specialty } from '../../types/profile'

const LONG = 30 * 60_000 // les référentiels changent rarement : cache de 30 min

export const referentialsApi = {
  categories: () => apiClient.get<Category[]>('/professions/categories/').then((r) => r.data),
  professions: (category?: Id) =>
    apiClient.get<Profession[]>('/professions/', { params: category ? { category } : {} }).then((r) => r.data),
  specialties: (profession: Id) =>
    apiClient.get<Specialty[]>(`/professions/${profession}/specialties/`).then((r) => r.data),
  skills: (q: string, profession?: Id) =>
    apiClient
      .get<Skill[]>('/skills/', { params: { q, ...(profession ? { profession } : {}) } })
      .then((r) => r.data),
  suggestProfession: (payload: { name: string; category: Id | null; description: string }) =>
    apiClient.post('/professions/suggestions/', payload).then((r) => r.data),
  languages: () => apiClient.get<Language[]>('/languages/').then((r) => r.data),
  regions: () => apiClient.get<Location[]>('/locations/regions/').then((r) => r.data),
  prefectures: (region: Id) =>
    apiClient.get<Location[]>('/locations/prefectures/', { params: { region } }).then((r) => r.data),
  communes: (prefecture: Id) =>
    apiClient.get<Location[]>('/locations/communes/', { params: { prefecture } }).then((r) => r.data),
  children: (location: Id) => apiClient.get<Location[]>(`/locations/${location}/children/`).then((r) => r.data),
  searchLocations: (q: string) => apiClient.get<Location[]>('/locations/search/', { params: { q } }).then((r) => r.data),
}

export const useCategories = () =>
  useQuery({ queryKey: ['ref', 'categories'], queryFn: referentialsApi.categories, staleTime: LONG })

export const useProfessions = (category?: Id | null) =>
  useQuery({
    queryKey: ['ref', 'professions', category ?? 'all'],
    queryFn: () => referentialsApi.professions(category ?? undefined),
    enabled: Boolean(category),
    staleTime: LONG,
  })

export const useSpecialties = (profession?: Id | null) =>
  useQuery({
    queryKey: ['ref', 'specialties', profession],
    queryFn: () => referentialsApi.specialties(profession as Id),
    enabled: Boolean(profession),
    staleTime: LONG,
  })

export const useLanguages = () =>
  useQuery({ queryKey: ['ref', 'languages'], queryFn: referentialsApi.languages, staleTime: LONG })

export const useRegions = () => useQuery({ queryKey: ['ref', 'regions'], queryFn: referentialsApi.regions, staleTime: LONG })

export const usePrefectures = (region?: Id | null) =>
  useQuery({
    queryKey: ['ref', 'prefectures', region],
    queryFn: () => referentialsApi.prefectures(region as Id),
    enabled: Boolean(region),
    staleTime: LONG,
  })

export const useCommunes = (prefecture?: Id | null) =>
  useQuery({
    queryKey: ['ref', 'communes', prefecture],
    queryFn: () => referentialsApi.communes(prefecture as Id),
    enabled: Boolean(prefecture),
    staleTime: LONG,
  })

export const useLocalChildren = (location?: Id | null) =>
  useQuery({
    queryKey: ['ref', 'children', location],
    queryFn: () => referentialsApi.children(location as Id),
    enabled: Boolean(location),
    staleTime: LONG,
  })
