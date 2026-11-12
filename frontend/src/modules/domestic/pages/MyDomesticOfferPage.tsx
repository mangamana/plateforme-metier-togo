import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { ConfirmDialog } from '../../../components/common/ConfirmDialog'
import { LoadingState } from '../../../components/common/EmptyState'
import { Badge } from '../../../components/ui/Badge'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { Checkbox, Field, FormAlert, SelectInput, TextArea, TextInput } from '../../../components/ui/Form'
import type { DomesticOffer } from '../../../types/phase9'
import { errorMessage } from '../../../utils/errors'
import { useRegions } from '../../referentials/api'
import { domesticApi, type OfferPayload } from '../api'
import { prettyPhone } from '../phone'

const AVAILABILITY = [
  ['LIVE_IN', 'Logé(e) chez l’employeur'], ['DAILY', 'Tous les jours (je rentre le soir)'], ['PART_TIME', 'Quelques jours par semaine'], ['ONE_OFF', 'Travaux ponctuels'],
]
const EMPTY: OfferPayload = {
  provider_type: 'PERSON', display_name: '', services: [], description: '', experience_years: 0, availability: 'DAILY',
  expected_pay: null, pay_period: '', location: null, neighborhood: '', languages: '', contact_phone: '', has_whatsapp: false,
}
const fromOffer = (o: DomesticOffer): OfferPayload => ({
  provider_type: o.provider_type, display_name: o.display_name, services: o.services, description: o.description,
  experience_years: o.experience_years, availability: o.availability, expected_pay: o.expected_pay, pay_period: o.pay_period,
  location: o.location, neighborhood: o.neighborhood, languages: o.languages, contact_phone: o.contact_phone, has_whatsapp: o.has_whatsapp,
})

function StatusPanel({ offer }: { offer: DomesticOffer }) {
  const queryClient = useQueryClient()
  const [consent, setConsent] = useState(false)
  const [confirmWithdraw, setConfirmWithdraw] = useState(false)
  const refresh = () => queryClient.invalidateQueries({ queryKey: ['domestic'] })
  const publish = useMutation({ mutationFn: () => domesticApi.publish(consent), onSuccess: refresh })
  const pause = useMutation({ mutationFn: domesticApi.pause, onSuccess: refresh })
  const withdraw = useMutation({ mutationFn: domesticApi.withdraw, onSuccess: () => { setConfirmWithdraw(false); return refresh() } })
  const live = offer.status === 'PUBLISHED'
  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-xl font-bold text-primary-900">Ma fiche</h2>
        <Badge tone={live ? 'success' : offer.status === 'SUSPENDED' ? 'danger' : 'warning'}>{offer.status_label}</Badge>
      </div>
      {offer.status_note && <FormAlert tone="info">{offer.status_note}</FormAlert>}
      {live ? (
        <>
          <p className="text-lg">Votre fiche est visible. Les membres vérifiés voient le numéro <strong>{prettyPhone(offer.contact_phone)}</strong> et peuvent vous appeler.</p>
          <Button variant="secondary" onClick={() => pause.mutate()} disabled={pause.isPending}>Mettre en pause (je ne suis plus disponible)</Button>
        </>
      ) : offer.status !== 'SUSPENDED' ? (
        <>
          <p className="text-lg">Votre fiche n’est pas encore visible. Pour la publier, acceptez que votre numéro soit montré aux membres connectés.</p>
          <Checkbox label={`J’accepte que mon numéro ${prettyPhone(offer.contact_phone)} soit visible des membres de la plateforme.`} checked={consent} onChange={(e) => setConsent(e.target.checked)} />
          <Button size="lg" onClick={() => publish.mutate()} disabled={!consent || publish.isPending}>Publier ma fiche</Button>
        </>
      ) : null}
      {(publish.isError || pause.isError) && <FormAlert tone="error">{errorMessage(publish.error ?? pause.error)}</FormAlert>}
      <Button variant="ghost" onClick={() => setConfirmWithdraw(true)}>Supprimer ma fiche et mon numéro</Button>
      {confirmWithdraw && (
        <ConfirmDialog open title="Supprimer ma fiche ?" confirmLabel="Oui, supprimer" danger busy={withdraw.isPending} onCancel={() => setConfirmWithdraw(false)} onConfirm={() => withdraw.mutate()}>
          <p>Votre fiche et votre numéro seront effacés. Vous pourrez en créer une nouvelle plus tard.</p>
        </ConfirmDialog>
      )}
    </Card>
  )
}

/** Espace de la personne ou de l'agence qui propose des services à domicile. */
export function MyDomesticOfferPage() {
  const queryClient = useQueryClient()
  const regions = useRegions()
  const services = useQuery({ queryKey: ['domestic', 'services'], queryFn: domesticApi.services, staleTime: 3_600_000 })
  const mine = useQuery({ queryKey: ['domestic', 'mine'], queryFn: domesticApi.mine })
  const [form, setForm] = useState<OfferPayload>(EMPTY)
  const [loadedFor, setLoadedFor] = useState<string | null>(null)
  if (mine.data && loadedFor !== mine.data.id + mine.data.contact_phone) {
    setLoadedFor(mine.data.id + mine.data.contact_phone)
    setForm(fromOffer(mine.data))
  }
  const set = <K extends keyof OfferPayload>(key: K, value: OfferPayload[K]) => setForm((f) => ({ ...f, [key]: value }))
  const toggle = (code: string) => set('services', form.services.includes(code) ? form.services.filter((s) => s !== code) : [...form.services, code])
  const save = useMutation({
    mutationFn: () => domesticApi.save({ ...form, expected_pay: form.expected_pay || null, pay_period: form.expected_pay ? form.pay_period : '' }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['domestic'] }),
  })
  if (mine.isPending) return <Container className="py-8"><LoadingState /></Container>

  return (
    <Container className="max-w-2xl space-y-5 py-8">
      <h1 className="text-3xl font-bold text-primary-900">Je propose mes services à domicile</h1>
      <p className="text-lg text-muted">Remplissez votre fiche. Les personnes qui cherchent une aide pourront vous appeler directement.</p>
      {mine.data && <StatusPanel offer={mine.data} />}
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); save.mutate() }}>
        <Field label="Je suis">
          {({ inputId }) => <SelectInput id={inputId} value={form.provider_type} onChange={(e) => set('provider_type', e.target.value)}><option value="PERSON">Une personne</option><option value="AGENCY">Une agence ou un bureau de placement</option></SelectInput>}
        </Field>
        <Field label="Nom affiché" hint="Ex. Ama, ménagère expérimentée">{({ inputId }) => <TextInput id={inputId} required minLength={2} maxLength={100} value={form.display_name} onChange={(e) => set('display_name', e.target.value)} />}</Field>
        <fieldset className="space-y-1">
          <legend className="text-base font-medium text-ink">Services que je propose</legend>
          {services.data?.map((s) => <Checkbox key={s.code} label={s.label} checked={form.services.includes(s.code)} onChange={() => toggle(s.code)} />)}
        </fieldset>
        <Field label="Ma disponibilité">{({ inputId }) => <SelectInput id={inputId} value={form.availability} onChange={(e) => set('availability', e.target.value)}>{AVAILABILITY.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</SelectInput>}</Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Années d’expérience">{({ inputId }) => <TextInput id={inputId} inputMode="numeric" value={form.experience_years} onChange={(e) => set('experience_years', Number(e.target.value.replace(/\D/g, '')) || 0)} />}</Field>
          <Field label="Langues parlées" optional>{({ inputId }) => <TextInput id={inputId} maxLength={120} value={form.languages} onChange={(e) => set('languages', e.target.value)} />}</Field>
          <Field label="Rémunération souhaitée (FCFA)" optional>{({ inputId }) => <TextInput id={inputId} inputMode="numeric" value={form.expected_pay ?? ''} onChange={(e) => set('expected_pay', e.target.value ? Number(e.target.value.replace(/\D/g, '')) : null)} />}</Field>
          {form.expected_pay ? (
            <Field label="Par">{({ inputId }) => <SelectInput id={inputId} required value={form.pay_period} onChange={(e) => set('pay_period', e.target.value)}><option value="">Choisir…</option><option value="DAY">jour</option><option value="WEEK">semaine</option><option value="MONTH">mois</option></SelectInput>}</Field>
          ) : null}
          <Field label="Région" optional>
            {({ inputId }) => (
              <SelectInput id={inputId} value={form.location ?? ''} onChange={(e) => set('location', e.target.value ? Number(e.target.value) : null)}>
                <option value="">Non précisée</option>
                {regions.data?.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
              </SelectInput>
            )}
          </Field>
          <Field label="Quartier" optional>{({ inputId }) => <TextInput id={inputId} maxLength={120} value={form.neighborhood} onChange={(e) => set('neighborhood', e.target.value)} />}</Field>
        </div>
        <Field label="Numéro de téléphone à afficher" hint="Exemple : 90 12 34 56. Il sera visible des membres connectés, seulement si vous publiez.">
          {({ inputId }) => <TextInput id={inputId} type="tel" required inputMode="tel" value={form.contact_phone} onChange={(e) => set('contact_phone', e.target.value)} />}
        </Field>
        <Checkbox label="On peut me joindre sur WhatsApp à ce numéro" checked={form.has_whatsapp} onChange={(e) => set('has_whatsapp', e.target.checked)} />
        <Field label="Présentation" optional hint="Votre expérience, vos qualités, vos références.">{({ inputId }) => <TextArea id={inputId} rows={4} maxLength={2000} value={form.description} onChange={(e) => set('description', e.target.value)} />}</Field>
        {save.isError && <FormAlert tone="error">{errorMessage(save.error)}</FormAlert>}
        {save.isSuccess && <FormAlert tone="success">Fiche enregistrée. Publiez-la pour qu’on puisse vous trouver.</FormAlert>}
        <div className="flex flex-wrap gap-2">
          <Button type="submit" size="lg" disabled={save.isPending || form.services.length === 0}>Enregistrer ma fiche</Button>
          <ButtonLink to="/domestiques" variant="secondary" size="lg">Voir l’annuaire</ButtonLink>
        </div>
      </form>
    </Container>
  )
}
