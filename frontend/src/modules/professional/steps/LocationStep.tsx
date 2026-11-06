import { Crosshair, Info } from 'lucide-react'
import { useState } from 'react'
import { Button } from '../../../components/ui/Button'
import { Checkbox, Field, FormAlert, SelectInput, TextInput } from '../../../components/ui/Form'
import { ApiError } from '../../../services/api'
import type { Id, LocationPrecision, ProfessionalProfile } from '../../../types/profile'
import { useCommunes, useLocalChildren, usePrefectures, useRegions } from '../../referentials/api'
import { professionalApi } from '../api'
import { ServiceAreasManager } from '../components/ServiceAreasManager'
import { LOCATION_PRECISIONS } from '../labels'
import { useProfileMutation } from '../useSaveProfile'

const toId = (value: string): Id | null => (value ? Number(value) : null)

function LevelSelect({
  label,
  value,
  onChange,
  options,
  disabled,
  emptyLabel,
}: {
  label: string
  value: Id | null
  onChange: (value: Id | null) => void
  options: { id: Id; name: string }[] | undefined
  disabled?: boolean
  emptyLabel: string
}) {
  return (
    <Field label={label} optional={label !== 'Région'}>
      {({ inputId }) => (
        <SelectInput id={inputId} value={value ?? ''} disabled={disabled} onChange={(e) => onChange(toId(e.target.value))}>
          <option value="">{emptyLabel}</option>
          {options?.map((option) => (
            <option key={option.id} value={option.id}>
              {option.name}
            </option>
          ))}
        </SelectInput>
      )}
    </Field>
  )
}

export function LocationStep({ profile, onSaved }: { profile: ProfessionalProfile; onSaved: () => void }) {
  const [region, setRegion] = useState<Id | null>(profile.region?.id ?? null)
  const [prefecture, setPrefecture] = useState<Id | null>(profile.prefecture?.id ?? null)
  const [commune, setCommune] = useState<Id | null>(profile.commune?.id ?? null)
  const [quarter, setQuarter] = useState<Id | null>(profile.quarter?.id ?? null)
  const [localityDetails, setLocalityDetails] = useState(profile.locality_details)
  const [addressDetails, setAddressDetails] = useState(profile.address_details)
  const [precision, setPrecision] = useState<LocationPrecision>(profile.public_location_precision)
  const [canTravel, setCanTravel] = useState(profile.can_travel)
  const [remote, setRemote] = useState(profile.accepts_remote_work)
  const [coordinates, setCoordinates] = useState<{ latitude: string; longitude: string } | null>(
    profile.latitude && profile.longitude ? { latitude: profile.latitude, longitude: profile.longitude } : null,
  )
  const [gpsMessage, setGpsMessage] = useState<string | null>(null)

  const regions = useRegions()
  const prefectures = usePrefectures(region)
  const communes = useCommunes(prefecture)
  const quarters = useLocalChildren(commune)
  const save = useProfileMutation(professionalApi.update)

  const locateMe = () => {
    if (!('geolocation' in navigator)) {
      setGpsMessage('La géolocalisation n’est pas disponible sur cet appareil.')
      return
    }
    setGpsMessage('Recherche de votre position…')
    navigator.geolocation.getCurrentPosition(
      (position) => {
        setCoordinates({
          latitude: position.coords.latitude.toFixed(6),
          longitude: position.coords.longitude.toFixed(6),
        })
        setGpsMessage('Position relevée. Elle reste privée ; pensez à enregistrer.')
      },
      () => setGpsMessage('Position non obtenue (autorisation refusée ou signal indisponible).'),
      { enableHighAccuracy: false, timeout: 15_000 },
    )
  }

  const noPrefectures = Boolean(region) && prefectures.data?.length === 0

  return (
    <div className="space-y-8">
      <form
        className="space-y-5"
        onSubmit={async (event) => {
          event.preventDefault()
          await save.mutateAsync({
            region,
            prefecture,
            commune,
            quarter,
            locality_details: localityDetails,
            address_details: addressDetails,
            public_location_precision: precision,
            can_travel: canTravel,
            accepts_remote_work: remote,
            latitude: coordinates?.latitude ?? null,
            longitude: coordinates?.longitude ?? null,
          })
          onSaved()
        }}
      >
        {save.isError && (
          <FormAlert tone="error">{save.error instanceof ApiError ? save.error.message : 'Enregistrement impossible.'}</FormAlert>
        )}
        <div className="grid gap-5 sm:grid-cols-2">
          <LevelSelect
            label="Région"
            value={region}
            emptyLabel="Choisir une région…"
            options={regions.data}
            onChange={(value) => {
              setRegion(value)
              setPrefecture(null)
              setCommune(null)
              setQuarter(null)
            }}
          />
          <LevelSelect
            label="Préfecture"
            value={prefecture}
            disabled={!region || noPrefectures}
            emptyLabel={noPrefectures ? 'Non encore disponible' : 'Choisir une préfecture…'}
            options={prefectures.data}
            onChange={(value) => {
              setPrefecture(value)
              setCommune(null)
              setQuarter(null)
            }}
          />
          <LevelSelect
            label="Commune"
            value={commune}
            disabled={!prefecture}
            emptyLabel="Choisir une commune…"
            options={communes.data}
            onChange={(value) => {
              setCommune(value)
              setQuarter(null)
            }}
          />
          <LevelSelect
            label="Quartier ou village"
            value={quarter}
            disabled={!commune || quarters.data?.length === 0}
            emptyLabel="Choisir…"
            options={quarters.data}
            onChange={setQuarter}
          />
        </div>
        {noPrefectures && (
          <p className="flex items-start gap-2 text-sm text-muted">
            <Info aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
            Les préfectures, communes et quartiers seront ajoutés à partir du référentiel officiel. En attendant, précisez
            votre quartier ou village ci-dessous.
          </p>
        )}
        <Field label="Quartier ou village (saisie libre)" optional>
          {({ inputId }) => (
            <TextInput id={inputId} value={localityDetails} maxLength={120} onChange={(e) => setLocalityDetails(e.target.value)} />
          )}
        </Field>
        <Field label="Adresse précise (privée)" optional hint="Jamais affichée publiquement.">
          {({ inputId, describedBy }) => (
            <TextInput
              id={inputId}
              aria-describedby={describedBy}
              value={addressDetails}
              maxLength={255}
              onChange={(e) => setAddressDetails(e.target.value)}
            />
          )}
        </Field>

        <div className="space-y-2 rounded-2xl border border-line p-4">
          <p className="text-sm font-medium">Position GPS (facultative et privée)</p>
          <div className="flex flex-wrap items-center gap-2">
            <Button variant="secondary" onClick={locateMe}>
              <Crosshair aria-hidden="true" className="size-4" />
              Utiliser ma position actuelle
            </Button>
            {coordinates && (
              <Button variant="ghost" onClick={() => setCoordinates(null)}>
                Effacer la position
              </Button>
            )}
          </div>
          {coordinates && (
            <p className="text-sm text-muted">
              Position enregistrée : {coordinates.latitude}, {coordinates.longitude}
            </p>
          )}
          {gpsMessage && <p className="text-sm text-muted" role="status">{gpsMessage}</p>}
        </div>

        <Field label="Ce que le public voit de votre localisation">
          {({ inputId }) => (
            <SelectInput id={inputId} value={precision} onChange={(e) => setPrecision(e.target.value as LocationPrecision)}>
              {LOCATION_PRECISIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </SelectInput>
          )}
        </Field>
        <div>
          <Checkbox label="Je me déplace chez le client" checked={canTravel} onChange={(e) => setCanTravel(e.target.checked)} />
          <Checkbox label="Je peux travailler à distance" checked={remote} onChange={(e) => setRemote(e.target.checked)} />
        </div>
        <Button type="submit" size="lg" disabled={save.isPending}>
          {save.isPending ? 'Enregistrement…' : 'Enregistrer la localisation'}
        </Button>
      </form>

      <section aria-labelledby="areas-title" className="space-y-3">
        <h3 id="areas-title" className="font-semibold">
          Zones d’intervention
        </h3>
        <ServiceAreasManager />
      </section>
    </div>
  )
}
