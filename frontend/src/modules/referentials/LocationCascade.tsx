import { useState } from 'react'
import { Field, SelectInput } from '../../components/ui/Form'
import { useCommunes, usePrefectures, useRegions } from './api'

/**
 * Choix d'une localité : région → préfecture → commune. Les listes viennent de l'API (référentiel
 * administrable) ; `onChange` reçoit la localité la plus précise choisie, ou null si rien n'est choisi.
 */
export function LocationCascade({ onChange }: { onChange: (locationId: number | null) => void }) {
  const [region, setRegion] = useState('')
  const [prefecture, setPrefecture] = useState('')
  const [commune, setCommune] = useState('')
  const regions = useRegions()
  const prefectures = usePrefectures(region ? Number(region) : null)
  const communes = useCommunes(prefecture ? Number(prefecture) : null)

  const emit = (r: string, p: string, c: string) => {
    const chosen = c || p || r
    onChange(chosen ? Number(chosen) : null)
  }
  return (
    <div className="grid gap-4 sm:grid-cols-3">
      <Field label="Région" optional>
        {({ inputId }) => (
          <SelectInput
            id={inputId}
            value={region}
            onChange={(event) => {
              setRegion(event.target.value)
              setPrefecture('')
              setCommune('')
              emit(event.target.value, '', '')
            }}
          >
            <option value="">—</option>
            {regions.data?.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </SelectInput>
        )}
      </Field>
      <Field label="Préfecture" optional>
        {({ inputId }) => (
          <SelectInput
            id={inputId}
            value={prefecture}
            disabled={!region || (prefectures.data?.length ?? 0) === 0}
            onChange={(event) => {
              setPrefecture(event.target.value)
              setCommune('')
              emit(region, event.target.value, '')
            }}
          >
            <option value="">—</option>
            {prefectures.data?.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </SelectInput>
        )}
      </Field>
      <Field label="Commune" optional>
        {({ inputId }) => (
          <SelectInput
            id={inputId}
            value={commune}
            disabled={!prefecture || (communes.data?.length ?? 0) === 0}
            onChange={(event) => {
              setCommune(event.target.value)
              emit(region, prefecture, event.target.value)
            }}
          >
            <option value="">—</option>
            {communes.data?.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </SelectInput>
        )}
      </Field>
    </div>
  )
}
