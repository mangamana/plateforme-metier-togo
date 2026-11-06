import type { FieldError, UseFormRegisterReturn } from 'react-hook-form'
import { Field, SelectInput, TextInput } from '../../../components/ui/Form'
import { COUNTRIES } from '../phone'

/** Indicatif pays + numéro national (le Togo est proposé par défaut). */
export function PhoneField({
  countryField,
  phoneField,
  error,
  label = 'Numéro de téléphone',
}: {
  countryField: UseFormRegisterReturn
  phoneField: UseFormRegisterReturn
  error?: FieldError
  label?: string
}) {
  return (
    <Field label={label} error={error?.message} hint="Exemple : 90 12 34 56">
      {({ inputId, describedBy, invalid }) => (
        <div className="flex gap-2">
          {/* Indicatif en premier : il reste visible même si le nom du pays est tronqué sur mobile. */}
          <div className="w-36 shrink-0">
            <SelectInput {...countryField} aria-label="Indicatif pays">
              {COUNTRIES.map((country) => (
                <option key={country.iso} value={country.iso}>
                  +{country.dialCode} {country.name}
                </option>
              ))}
            </SelectInput>
          </div>
          <div className="min-w-0 flex-1">
            <TextInput
              {...phoneField}
              id={inputId}
              type="tel"
              inputMode="tel"
              autoComplete="tel-national"
              aria-describedby={describedBy}
              aria-invalid={invalid}
            />
          </div>
        </div>
      )}
    </Field>
  )
}
