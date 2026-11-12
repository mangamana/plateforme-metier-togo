import { useQuery } from '@tanstack/react-query'
import { Users } from 'lucide-react'
import { useState } from 'react'
import { useParams, useSearchParams } from 'react-router'
import { ReportButton } from '../../../components/common/ReportButton'
import { EmptyState, ErrorState, LoadingState } from '../../../components/common/EmptyState'
import { Pagination } from '../../../components/common/Pagination'
import { ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { Field, FormAlert, SelectInput, TextInput } from '../../../components/ui/Form'
import { useDebouncedValue } from '../../../hooks/useDebouncedValue'
import { useAuth } from '../../auth/useAuth'
import { useRegions } from '../../referentials/api'
import { domesticApi } from '../api'
import { ContactButtons, OfferCard } from '../components/OfferCard'

export const SAFETY = 'Avant d’engager une personne : demandez des références, rencontrez-la, et ne payez jamais à l’avance.'

const AVAILABILITY = [
  ['LIVE_IN', 'Logé(e) chez l’employeur'], ['DAILY', 'Tous les jours'], ['PART_TIME', 'Quelques jours par semaine'], ['ONE_OFF', 'Travaux ponctuels'],
]

/** Annuaire : fiches des personnes et agences qui proposent des services à domicile. */
export function DomesticPage() {
  const { status } = useAuth()
  const [params, setParams] = useSearchParams()
  const [text, setText] = useState(params.get('q') ?? '')
  const debounced = useDebouncedValue(text)
  const regions = useRegions()
  const services = useQuery({ queryKey: ['domestic', 'services'], queryFn: domesticApi.services, staleTime: 3_600_000 })
  const value = (name: string) => params.get(name) ?? ''
  const page = Number(params.get('page') ?? '1') || 1
  const filters = { q: debounced, service: value('service'), availability: value('availability'), region: value('region'), type: value('type') }
  const results = useQuery({ queryKey: ['domestic', 'list', filters, page, status], queryFn: () => domesticApi.list({ ...filters, page }) })
  const update = (name: string, next: string) => {
    const copy = new URLSearchParams(params)
    if (next) copy.set(name, next)
    else copy.delete(name)
    copy.delete('page')
    setParams(copy, { replace: true })
  }

  return (
    <Container className="max-w-4xl space-y-6 py-8">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-3xl font-bold text-primary-900">Aide à domicile</h1>
          <p className="mt-1 text-lg text-muted">Trouvez une personne pour le ménage, la cuisine, les enfants… et appelez-la directement.</p>
        </div>
        <ButtonLink to="/mes-offres-domestiques" variant="accent">Je propose mes services</ButtonLink>
      </div>
      <FormAlert tone="info">{SAFETY}</FormAlert>

      <form role="search" aria-label="Chercher une aide à domicile" className="grid gap-3 rounded-3xl border-2 border-line bg-white p-4 sm:grid-cols-2" onSubmit={(e) => e.preventDefault()}>
        <Field label="Je cherche quelqu’un pour">
          {({ inputId }) => (
            <SelectInput id={inputId} value={value('service')} onChange={(e) => update('service', e.target.value)}>
              <option value="">Tous les services</option>
              {services.data?.map((s) => <option key={s.code} value={s.code}>{s.label}</option>)}
            </SelectInput>
          )}
        </Field>
        <Field label="Disponibilité">
          {({ inputId }) => (
            <SelectInput id={inputId} value={value('availability')} onChange={(e) => update('availability', e.target.value)}>
              <option value="">Peu importe</option>
              {AVAILABILITY.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </SelectInput>
          )}
        </Field>
        <Field label="Région">
          {({ inputId }) => (
            <SelectInput id={inputId} value={value('region')} onChange={(e) => update('region', e.target.value)}>
              <option value="">Toutes</option>
              {regions.data?.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
            </SelectInput>
          )}
        </Field>
        <Field label="Nom ou quartier">
          {({ inputId }) => <TextInput id={inputId} type="search" value={text} onChange={(e) => setText(e.target.value)} onBlur={() => update('q', text.trim())} />}
        </Field>
      </form>

      {results.isPending && <LoadingState />}
      {results.isError && <ErrorState error={results.error} onRetry={() => results.refetch()} />}
      {results.data?.count === 0 && <EmptyState icon={Users} title="Personne ne correspond">Changez vos choix ou revenez plus tard.</EmptyState>}
      {results.data && results.data.count > 0 && (
        <>
          <p role="status" className="text-base text-muted">{results.data.count} fiche(s)</p>
          <ul className="space-y-4">{results.data.results.map((offer) => <OfferCard key={offer.id} offer={offer} />)}</ul>
          <Pagination page={page} count={results.data.count} onChange={(next) => { const copy = new URLSearchParams(params); copy.set('page', String(next)); setParams(copy) }} />
        </>
      )}
    </Container>
  )
}

export function DomesticDetailPage() {
  const { id = '' } = useParams()
  const { status } = useAuth()
  const offer = useQuery({ queryKey: ['domestic', 'offer', id, status], queryFn: () => domesticApi.get(id) })
  if (offer.isPending) return <Container className="py-8"><LoadingState /></Container>
  if (offer.isError) return <Container className="py-8"><ErrorState error={offer.error} onRetry={() => offer.refetch()} /></Container>
  const item = offer.data
  return (
    <Container className="max-w-2xl space-y-4 py-8">
      <h1 className="text-3xl font-bold text-primary-900">{item.display_name}</h1>
      <p className="text-lg text-muted">{item.provider_label} · {item.availability_label}</p>
      <Card className="space-y-2">
        <h2 className="text-xl font-bold text-primary-900">Services proposés</h2>
        <ul className="list-disc pl-6 text-lg">{item.service_labels.map((s) => <li key={s}>{s}</li>)}</ul>
        {item.experience_years > 0 && <p className="text-lg">{item.experience_years} an(s) d’expérience</p>}
        {item.pay_label && <p className="text-lg">Rémunération souhaitée : {item.pay_label}</p>}
        {item.languages && <p className="text-lg">Langues : {item.languages}</p>}
        <p className="text-lg text-muted">{[item.neighborhood, item.location_label].filter(Boolean).join(' · ')}</p>
        {item.description && <p className="whitespace-pre-line text-lg">{item.description}</p>}
      </Card>
      <Card className="space-y-3">
        <h2 className="text-xl font-bold text-primary-900">Contacter</h2>
        <ContactButtons offer={item} />
      </Card>
      <FormAlert tone="info">{SAFETY}</FormAlert>
      {status === 'authenticated' && !item.is_mine && item.status === 'PUBLISHED' && <ReportButton targetType="domestic_offer" targetId={item.id} />}
      <ButtonLink to="/domestiques" variant="secondary">Retour à la liste</ButtonLink>
    </Container>
  )
}
