import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { Button } from '../../../components/ui/Button'
import { Checkbox, Field, FormAlert, SelectInput, TextArea, TextInput } from '../../../components/ui/Form'
import { ApiError } from '../../../services/api'
import type { Id, ProfessionalProfile } from '../../../types/profile'
import { referentialsApi, useCategories, useProfessions, useSpecialties } from '../../referentials/api'
import { professionalApi } from '../api'
import { useProfileMutation } from '../useSaveProfile'

function MissingProfessionForm({ categoryId }: { categoryId: Id | null }) {
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const suggest = useMutation({
    mutationFn: () => referentialsApi.suggestProfession({ name, category: categoryId, description }),
  })

  if (suggest.isSuccess) {
    return (
      <FormAlert tone="success">
        Merci ! Votre proposition « {name} » sera examinée par l’administration. En attendant, choisissez le métier le plus
        proche ou « Autres métiers ».
      </FormAlert>
    )
  }

  return (
    <form
      className="space-y-3 rounded-2xl bg-sand-50 p-4"
      onSubmit={(event) => {
        event.preventDefault()
        if (name.trim().length >= 3) suggest.mutate()
      }}
    >
      <p className="text-sm font-medium">Signaler un métier manquant</p>
      <Field label="Nom du métier">
        {({ inputId }) => <TextInput id={inputId} value={name} onChange={(e) => setName(e.target.value)} maxLength={120} />}
      </Field>
      <Field label="Précisions" optional>
        {({ inputId }) => (
          <TextArea id={inputId} rows={2} value={description} onChange={(e) => setDescription(e.target.value)} maxLength={1000} />
        )}
      </Field>
      {suggest.isError && (
        <FormAlert tone="error">
          {suggest.error instanceof ApiError
            ? (suggest.error.fields?.name?.join(' ') ?? suggest.error.message)
            : 'Envoi impossible.'}
        </FormAlert>
      )}
      <Button type="submit" variant="secondary" disabled={name.trim().length < 3 || suggest.isPending}>
        {suggest.isPending ? 'Envoi…' : 'Proposer ce métier'}
      </Button>
    </form>
  )
}

export function ProfessionStep({ profile, onSaved }: { profile: ProfessionalProfile; onSaved: () => void }) {
  const categories = useCategories()
  const [categoryId, setCategoryId] = useState<Id | null>(profile.main_profession?.category.id ?? null)
  const [professionId, setProfessionId] = useState<Id | null>(profile.main_profession?.id ?? null)
  const [specialtyIds, setSpecialtyIds] = useState<Set<Id>>(
    () => new Set(profile.specialties.filter((s) => s.profession_id === profile.main_profession?.id).map((s) => s.id)),
  )
  const [showSuggestion, setShowSuggestion] = useState(false)
  const professions = useProfessions(categoryId)
  const specialties = useSpecialties(professionId)
  const save = useProfileMutation(professionalApi.update)

  const toggleSpecialty = (id: Id) =>
    setSpecialtyIds((current) => {
      const next = new Set(current)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })

  return (
    <div className="space-y-5">
    <form
      className="space-y-5"
      onSubmit={async (event) => {
        event.preventDefault()
        await save.mutateAsync({ main_profession: professionId, specialties: [...specialtyIds] })
        onSaved()
      }}
    >
      {save.isError && (
        <FormAlert tone="error">{save.error instanceof ApiError ? save.error.message : 'Enregistrement impossible.'}</FormAlert>
      )}
      <div className="grid gap-5 sm:grid-cols-2">
        <Field label="Catégorie">
          {({ inputId }) => (
            <SelectInput
              id={inputId}
              value={categoryId ?? ''}
              onChange={(event) => {
                setCategoryId(event.target.value ? Number(event.target.value) : null)
                setProfessionId(null)
                setSpecialtyIds(new Set())
              }}
            >
              <option value="">Choisir une catégorie…</option>
              {categories.data?.map((category) => (
                <option key={category.id} value={category.id}>
                  {category.name}
                </option>
              ))}
            </SelectInput>
          )}
        </Field>
        <Field label="Métier principal">
          {({ inputId }) => (
            <SelectInput
              id={inputId}
              value={professionId ?? ''}
              disabled={!categoryId || professions.isPending}
              onChange={(event) => {
                setProfessionId(event.target.value ? Number(event.target.value) : null)
                setSpecialtyIds(new Set())
              }}
            >
              <option value="">{categoryId ? 'Choisir un métier…' : 'Choisissez d’abord une catégorie'}</option>
              {professions.data?.map((profession) => (
                <option key={profession.id} value={profession.id}>
                  {profession.name}
                </option>
              ))}
            </SelectInput>
          )}
        </Field>
      </div>

      {professionId && specialties.data && specialties.data.length > 0 && (
        <fieldset className="space-y-1">
          <legend className="mb-1 text-sm font-medium">Spécialités (facultatives)</legend>
          <div className="grid gap-x-4 sm:grid-cols-2">
            {specialties.data.map((specialty) => (
              <Checkbox
                key={specialty.id}
                label={specialty.name}
                checked={specialtyIds.has(specialty.id)}
                onChange={() => toggleSpecialty(specialty.id)}
              />
            ))}
          </div>
        </fieldset>
      )}

      <div className="flex flex-wrap gap-3">
        <Button type="submit" size="lg" disabled={save.isPending}>
          {save.isPending ? 'Enregistrement…' : 'Enregistrer et continuer'}
        </Button>
        <Button variant="ghost" onClick={() => setShowSuggestion((value) => !value)}>
          Mon métier n’est pas dans la liste
        </Button>
      </div>
    </form>
    {/* Formulaire distinct (un formulaire ne peut pas en contenir un autre). */}
    {showSuggestion && <MissingProfessionForm categoryId={categoryId} />}
    </div>
  )
}
