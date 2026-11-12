import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useNavigate, useParams } from 'react-router'
import { LoadingState } from '../../../components/common/EmptyState'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { Checkbox, Field, FormAlert, SelectInput, TextArea, TextInput } from '../../../components/ui/Form'
import { errorMessage } from '../../../utils/errors'
import { useRegions } from '../../referentials/api'
import { housingApi, type PropertyPayload } from '../api'

const TYPES = [
  ['HOUSE', 'Maison'], ['APARTMENT', 'Appartement'], ['STUDIO', 'Studio'], ['ROOM', 'Chambre'], ['SHOP', 'Boutique ou local'], ['LAND', 'Terrain'],
]

const EMPTY: PropertyPayload = {
  offer: 'RENT', property_type: 'HOUSE', title: '', description: '', price: 0, deposit_months: 0, bedrooms: 0, bathrooms: 0,
  surface_m2: null, furnished: false, has_water: true, has_electricity: true, location: null, neighborhood: '', address_details: '',
}

function Photos({ propertyId }: { propertyId: string }) {
  const queryClient = useQueryClient()
  const property = useQuery({ queryKey: ['housing', 'property', propertyId], queryFn: () => housingApi.get(propertyId) })
  const refresh = () => queryClient.invalidateQueries({ queryKey: ['housing'] })
  const add = useMutation({ mutationFn: (file: File) => housingApi.addPhoto(propertyId, file), onSuccess: refresh })
  const remove = useMutation({ mutationFn: (photoId: string) => housingApi.removePhoto(propertyId, photoId), onSuccess: refresh })
  return (
    <Card className="space-y-3">
      <h2 className="text-xl font-bold text-primary-900">Photos ({property.data?.photos.length ?? 0} sur 8)</h2>
      <p className="text-base text-muted">Des photos claires donnent plus de visites. Prenez la façade, le salon, les chambres et la cour.</p>
      <ul className="flex flex-wrap gap-3">
        {property.data?.photos.map((photo) => (
          <li key={photo.id} className="space-y-1">
            {photo.thumbnail_url && <img src={photo.thumbnail_url} alt="" className="size-24 rounded-xl object-cover" />}
            <Button variant="secondary" onClick={() => remove.mutate(photo.id)} disabled={remove.isPending} aria-label="Retirer cette photo">Retirer</Button>
          </li>
        ))}
      </ul>
      <Field label="Ajouter une photo" hint="JPG, PNG ou WebP.">
        {({ inputId }) => (
          <input id={inputId} type="file" accept="image/jpeg,image/png,image/webp" disabled={add.isPending || (property.data?.photos.length ?? 0) >= 8}
            onChange={(e) => { const file = e.target.files?.[0]; if (file) add.mutate(file); e.target.value = '' }} />
        )}
      </Field>
      {(add.isError || remove.isError) && <FormAlert tone="error">{errorMessage(add.error ?? remove.error)}</FormAlert>}
    </Card>
  )
}

/** Création et modification d'un logement (brouillon jusqu'à la publication). */
export function PropertyFormPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const regions = useRegions()
  const existing = useQuery({ queryKey: ['housing', 'property', id], queryFn: () => housingApi.get(id as string), enabled: Boolean(id) })
  const [form, setForm] = useState<PropertyPayload>(EMPTY)
  const [loadedFor, setLoadedFor] = useState<string | null>(null)
  if (existing.data && loadedFor !== existing.data.id) {
    const p = existing.data
    setLoadedFor(p.id)
    setForm({ offer: p.offer, property_type: p.property_type, title: p.title, description: p.description, price: p.price, deposit_months: p.deposit_months, bedrooms: p.bedrooms, bathrooms: p.bathrooms, surface_m2: p.surface_m2, furnished: p.furnished, has_water: p.has_water, has_electricity: p.has_electricity, location: p.location, neighborhood: p.neighborhood, address_details: p.address_details })
  }
  const set = <K extends keyof PropertyPayload>(key: K, value: PropertyPayload[K]) => setForm((f) => ({ ...f, [key]: value }))
  const num = (value: string) => Number(value.replace(/\D/g, '')) || 0
  const land = form.property_type === 'LAND'

  const save = useMutation({
    mutationFn: () => (id ? housingApi.update(id, form) : housingApi.create(form)),
    onSuccess: async (saved) => {
      await queryClient.invalidateQueries({ queryKey: ['housing'] })
      if (!id) navigate(`/logements/${saved.id}/modifier`, { replace: true })
    },
  })
  if (id && existing.isPending) return <Container className="py-8"><LoadingState /></Container>

  return (
    <Container className="max-w-2xl space-y-5 py-8">
      <h1 className="text-3xl font-bold text-primary-900">{id ? 'Modifier mon logement' : 'Publier un logement'}</h1>
      <p className="text-lg text-muted">Votre annonce reste cachée tant que vous ne la publiez pas. L’adresse exacte n’est jamais montrée au public.</p>
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate() }}>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Je veux">
            {({ inputId }) => <SelectInput id={inputId} value={form.offer} onChange={(e) => set('offer', e.target.value)}><option value="RENT">Louer</option><option value="SALE">Vendre</option></SelectInput>}
          </Field>
          <Field label="Type de logement">
            {({ inputId }) => <SelectInput id={inputId} value={form.property_type} onChange={(e) => set('property_type', e.target.value)}>{TYPES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</SelectInput>}
          </Field>
        </div>
        <Field label="Titre de l’annonce" hint="Ex. Maison de 3 chambres à Agoè">{({ inputId }) => <TextInput id={inputId} required minLength={5} maxLength={140} value={form.title} onChange={(e) => set('title', e.target.value)} />}</Field>
        <Field label="Description" hint="Décrivez le logement (20 caractères minimum).">{({ inputId }) => <TextArea id={inputId} required minLength={20} rows={5} maxLength={4000} value={form.description} onChange={(e) => set('description', e.target.value)} />}</Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={form.offer === 'RENT' ? 'Loyer par mois (FCFA)' : 'Prix de vente (FCFA)'}>{({ inputId }) => <TextInput id={inputId} inputMode="numeric" required value={form.price} onChange={(e) => set('price', num(e.target.value))} />}</Field>
          {form.offer === 'RENT' && <Field label="Mois de caution">{({ inputId }) => <TextInput id={inputId} inputMode="numeric" value={form.deposit_months ?? 0} onChange={(e) => set('deposit_months', num(e.target.value))} />}</Field>}
          {!land && <Field label="Nombre de chambres">{({ inputId }) => <TextInput id={inputId} inputMode="numeric" value={form.bedrooms ?? 0} onChange={(e) => set('bedrooms', num(e.target.value))} />}</Field>}
          {!land && <Field label="Salles d’eau (douches, WC)">{({ inputId }) => <TextInput id={inputId} inputMode="numeric" value={form.bathrooms ?? 0} onChange={(e) => set('bathrooms', num(e.target.value))} />}</Field>}
          <Field label="Surface en m²" optional>{({ inputId }) => <TextInput id={inputId} inputMode="numeric" value={form.surface_m2 ?? ''} onChange={(e) => set('surface_m2', e.target.value ? num(e.target.value) : null)} />}</Field>
          <Field label="Région" optional>
            {({ inputId }) => (
              <SelectInput id={inputId} value={form.location ?? ''} onChange={(e) => set('location', e.target.value ? Number(e.target.value) : null)}>
                <option value="">Non précisée</option>
                {regions.data?.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
              </SelectInput>
            )}
          </Field>
          <Field label="Quartier">{({ inputId }) => <TextInput id={inputId} maxLength={120} value={form.neighborhood ?? ''} onChange={(e) => set('neighborhood', e.target.value)} />}</Field>
        </div>
        <Field label="Adresse exacte (privée)" hint="Elle n’est donnée qu’aux personnes dont vous acceptez la visite." optional>
          {({ inputId }) => <TextInput id={inputId} maxLength={200} value={form.address_details ?? ''} onChange={(e) => set('address_details', e.target.value)} />}
        </Field>
        <div className="space-y-1">
          <Checkbox label="Eau courante" checked={form.has_water ?? true} onChange={(e) => set('has_water', e.target.checked)} />
          <Checkbox label="Électricité" checked={form.has_electricity ?? true} onChange={(e) => set('has_electricity', e.target.checked)} />
          {!land && <Checkbox label="Meublé" checked={form.furnished ?? false} onChange={(e) => set('furnished', e.target.checked)} />}
        </div>
        {save.isError && <FormAlert tone="error">{errorMessage(save.error)}</FormAlert>}
        {save.isSuccess && id && <FormAlert tone="success">Modifications enregistrées.</FormAlert>}
        <div className="flex flex-wrap gap-2">
          <Button type="submit" size="lg" disabled={save.isPending}>{id ? 'Enregistrer' : 'Continuer : ajouter des photos'}</Button>
          <ButtonLink to="/mes-logements" variant="secondary" size="lg">Retour à mes logements</ButtonLink>
        </div>
      </form>
      {id && <Photos propertyId={id} />}
    </Container>
  )
}
