import { useState } from 'react'
import { Button } from '../../../components/ui/Button'
import { Field, FormAlert, SelectInput, TextInput } from '../../../components/ui/Form'
import { ApiError } from '../../../services/api'
import type { AvailabilityStatus, PricingMode, ProfessionalProfile } from '../../../types/profile'
import { optionalNumber } from '../../../utils/format'
import { professionalApi } from '../api'
import { AVAILABILITY_OPTIONS, PRICING_MODES } from '../labels'
import { useProfileMutation } from '../useSaveProfile'

function errorText(error: unknown) {
  if (!(error instanceof ApiError)) return 'Enregistrement impossible.'
  const firstField = error.fields && Object.values(error.fields)[0]
  return firstField ? firstField.join(' ') : error.message
}

export function AvailabilityStep({ profile, onSaved }: { profile: ProfessionalProfile; onSaved: () => void }) {
  const [status, setStatus] = useState<AvailabilityStatus>(profile.availability_status)
  const [message, setMessage] = useState(profile.availability_message)
  const [mode, setMode] = useState<PricingMode>(profile.pricing_mode)
  const [min, setMin] = useState(profile.indicative_min_price?.toString() ?? '')
  const [max, setMax] = useState(profile.indicative_max_price?.toString() ?? '')
  const [localError, setLocalError] = useState<string | null>(null)
  const availability = useProfileMutation(professionalApi.updateAvailability)
  const pricing = useProfileMutation(professionalApi.update)
  const busy = availability.isPending || pricing.isPending
  const error = availability.error ?? pricing.error

  return (
    <form
      className="space-y-6"
      noValidate
      onSubmit={async (event) => {
        event.preventDefault()
        const minValue = optionalNumber(min)
        const maxValue = optionalNumber(max)
        if (minValue != null && maxValue != null && minValue > maxValue) {
          setLocalError('Le prix maximum doit être supérieur au minimum.')
          return
        }
        setLocalError(null)
        await availability.mutateAsync({ availability_status: status, availability_message: message })
        await pricing.mutateAsync({ pricing_mode: mode, indicative_min_price: minValue, indicative_max_price: maxValue })
        onSaved()
      }}
    >
      {(localError || error) && <FormAlert tone="error">{localError ?? errorText(error)}</FormAlert>}
      <fieldset className="space-y-4">
        <legend className="mb-2 font-semibold">Disponibilité</legend>
        <Field label="Statut">
          {({ inputId }) => (
            <SelectInput id={inputId} value={status} onChange={(e) => setStatus(e.target.value as AvailabilityStatus)}>
              {AVAILABILITY_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </SelectInput>
          )}
        </Field>
        <Field label="Message" optional hint="Ex. Disponible à partir du 15 du mois.">
          {({ inputId, describedBy }) => (
            <TextInput id={inputId} aria-describedby={describedBy} value={message} maxLength={200} onChange={(e) => setMessage(e.target.value)} />
          )}
        </Field>
      </fieldset>

      <fieldset className="space-y-4">
        <legend className="mb-2 font-semibold">Tarification indicative (facultative)</legend>
        <Field label="Mode de tarification">
          {({ inputId }) => (
            <SelectInput id={inputId} value={mode} onChange={(e) => setMode(e.target.value as PricingMode)}>
              {PRICING_MODES.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </SelectInput>
          )}
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Prix minimum (FCFA)" optional>
            {({ inputId }) => (
              <TextInput id={inputId} type="number" min={0} inputMode="numeric" value={min} onChange={(e) => setMin(e.target.value)} />
            )}
          </Field>
          <Field label="Prix maximum (FCFA)" optional>
            {({ inputId }) => (
              <TextInput id={inputId} type="number" min={0} inputMode="numeric" value={max} onChange={(e) => setMax(e.target.value)} />
            )}
          </Field>
        </div>
        <p className="text-xs text-muted">Les prix sont indicatifs. Aucun paiement n’est effectué sur la plateforme.</p>
      </fieldset>

      <Button type="submit" size="lg" disabled={busy}>
        {busy ? 'Enregistrement…' : 'Enregistrer et continuer'}
      </Button>
    </form>
  )
}
