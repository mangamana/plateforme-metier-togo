import { useQuery } from '@tanstack/react-query'
import { MapPin, Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { Button } from '../../../components/ui/Button'
import { FormAlert, TextInput } from '../../../components/ui/Form'
import { useDebouncedValue } from '../../../hooks/useDebouncedValue'
import { ApiError } from '../../../services/api'
import type { ServiceArea } from '../../../types/profile'
import { referentialsApi } from '../../referentials/api'
import { professionalApi } from '../api'
import { useCollection } from '../useCollection'

/** Zones d'intervention : plusieurs localités, avec un rayon facultatif. */
export function ServiceAreasManager() {
  const { query, create, remove } = useCollection<ServiceArea>('service-areas', professionalApi.serviceAreas)
  const [search, setSearch] = useState('')
  const [radius, setRadius] = useState('')
  const term = useDebouncedValue(search.trim())
  const results = useQuery({
    queryKey: ['ref', 'location-search', term],
    queryFn: () => referentialsApi.searchLocations(term),
    enabled: term.length >= 2,
  })
  const owned = new Set((query.data ?? []).map((area) => area.location))

  return (
    <div className="space-y-4">
      <div className="space-y-3 rounded-2xl bg-sand-50 p-4">
        <div className="grid gap-3 sm:grid-cols-[1fr_9rem]">
          <TextInput
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Rechercher une localité (région, préfecture, commune…)"
            aria-label="Rechercher une localité desservie"
          />
          <TextInput
            type="number"
            min={1}
            max={300}
            value={radius}
            onChange={(event) => setRadius(event.target.value)}
            placeholder="Rayon (km)"
            aria-label="Rayon d’intervention en kilomètres (facultatif)"
          />
        </div>
        {term.length >= 2 && (
          <ul className="space-y-1" aria-label="Localités trouvées">
            {results.isPending && <li className="text-sm text-muted">Recherche…</li>}
            {results.data?.length === 0 && (
              <li className="text-sm text-muted">
                Aucune localité trouvée. Seules les localités du référentiel officiel importé sont proposées.
              </li>
            )}
            {results.data?.map((location) => (
              <li key={location.id} className="flex items-center justify-between gap-2 rounded-xl bg-white px-3 py-2">
                <span>
                  {location.path_label} <span className="text-xs text-muted">({location.location_type_label})</span>
                </span>
                <Button
                  variant="ghost"
                  className="min-h-9"
                  disabled={owned.has(location.id) || create.isPending}
                  onClick={() =>
                    create.mutate(
                      { location: location.id, radius_km: radius ? Number(radius) : null },
                      { onSuccess: () => setSearch('') },
                    )
                  }
                >
                  <Plus aria-hidden="true" className="size-4" />
                  {owned.has(location.id) ? 'Déjà ajoutée' : 'Ajouter'}
                </Button>
              </li>
            ))}
          </ul>
        )}
      </div>
      {create.isError && (
        <FormAlert tone="error">{create.error instanceof ApiError ? create.error.message : 'Ajout impossible.'}</FormAlert>
      )}
      {query.data?.length === 0 && <p className="text-sm text-muted">Aucune zone d’intervention renseignée.</p>}
      <ul className="divide-y divide-line rounded-2xl border border-line bg-white empty:hidden" aria-label="Mes zones d’intervention">
        {query.data?.map((area) => (
          <li key={area.id} className="flex items-center justify-between gap-2 p-3">
            <span className="flex items-center gap-2">
              <MapPin aria-hidden="true" className="size-4 text-primary-700" />
              {area.location_label}
              {area.radius_km ? <span className="text-sm text-muted">(rayon {area.radius_km} km)</span> : null}
            </span>
            <Button
              variant="ghost"
              className="min-h-10 px-2"
              aria-label={`Retirer ${area.location_label}`}
              onClick={() => {
                if (window.confirm(`Retirer ${area.location_label} de vos zones ?`)) remove.mutate(area.id)
              }}
            >
              <Trash2 aria-hidden="true" className="size-4" />
            </Button>
          </li>
        ))}
      </ul>
    </div>
  )
}
