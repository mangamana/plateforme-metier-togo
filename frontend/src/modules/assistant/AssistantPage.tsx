import { useMutation, useQuery } from '@tanstack/react-query'
import { Search, Sparkles } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'
import { ErrorState, LoadingState } from '../../components/common/EmptyState'
import { Button } from '../../components/ui/Button'
import { Card } from '../../components/ui/Card'
import { Container } from '../../components/ui/Container'
import { Field, FormAlert, TextArea, TextInput } from '../../components/ui/Form'
import { useT } from '../../i18n/context'
import type { SearchCard } from '../../types/phase8'
import { errorMessage } from '../../utils/errors'
import { useAuth } from '../auth/useAuth'
import { assistantApi, type ChatTurn } from './api'
import { VoiceRecorder } from './VoiceRecorder'

const GROUPS: [keyof import('../../types/phase8').SearchResults['results'], string][] = [
  ['professionals', 'Professionnels'], ['jobs', 'Offres et missions'], ['trainings', 'Formations'], ['listings', 'Annonces'],
]

function Cards({ title, cards }: { title: string; cards: SearchCard[] }) {
  if (cards.length === 0) return null
  return (
    <section aria-label={title} className="space-y-2">
      <h3 className="text-sm font-semibold text-primary-900">{title}</h3>
      <ul className="grid gap-2 sm:grid-cols-2">
        {cards.map((card) => (
          <li key={card.type + card.id}>
            <Link to={card.link} className="block rounded-xl border border-line bg-white p-3 hover:bg-sand-100/60">
              <span className="font-medium text-primary-900">{card.title}</span>
              {card.subtitle && <span className="block text-sm text-muted">{card.subtitle}</span>}
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}

function SearchPanel({ transcription }: { transcription: boolean }) {
  const [query, setQuery] = useState('')
  const [submitted, setSubmitted] = useState('')
  const results = useQuery({ queryKey: ['ai', 'search', submitted], queryFn: () => assistantApi.search(submitted), enabled: submitted.length >= 3 })
  const transcribe = useMutation({
    mutationFn: ({ blob, name }: { blob: Blob; name: string }) => assistantApi.transcribe(blob, name),
    onSuccess: (text) => {
      setQuery(text)
      setSubmitted(text)
    },
  })
  return (
    <Card className="space-y-3">
      <h2 className="flex items-center gap-2 font-semibold text-primary-900"><Search aria-hidden="true" className="size-5" />Recherche en langage naturel</h2>
      <form className="space-y-2" onSubmit={(e) => { e.preventDefault(); setSubmitted(query.trim()) }}>
        <Field label="Que cherchez-vous ?" hint="Exemple : « je cherche un couturier à Lomé » ou « machine à coudre à louer ».">
          {({ inputId }) => <TextInput id={inputId} value={query} onChange={(e) => setQuery(e.target.value)} />}
        </Field>
        <div className="flex flex-wrap items-center gap-2">
          <Button type="submit" disabled={query.trim().length < 3}>Rechercher</Button>
          {transcription ? (
            <VoiceRecorder label="Recherche vocale" onRecorded={(blob, name) => transcribe.mutate({ blob, name })} disabled={transcribe.isPending} />
          ) : (
            <span className="text-xs text-muted">La recherche vocale n’est pas disponible : aucun moteur de transcription n’est configuré.</span>
          )}
        </div>
      </form>
      {transcribe.isError && <FormAlert tone="error">{errorMessage(transcribe.error)}</FormAlert>}
      {results.isFetching && <LoadingState />}
      {results.isError && <ErrorState error={results.error} onRetry={() => results.refetch()} />}
      {results.data && (
        <div className="space-y-3">
          <p role="status" className="text-sm text-muted">
            {results.data.total} résultat(s) — mots-clés retenus : {results.data.interpreted.keywords.join(', ') || 'aucun'}
          </p>
          {results.data.total === 0 && <p className="text-sm">Aucune donnée de la plateforme ne correspond. Essayez d’autres mots.</p>}
          {GROUPS.map(([key, title]) => <Cards key={key} title={title} cards={results.data.results[key]} />)}
        </div>
      )}
    </Card>
  )
}

function ChatPanel({ available, message }: { available: boolean; message: string }) {
  const [turns, setTurns] = useState<ChatTurn[]>([])
  const [text, setText] = useState('')
  const ask = useMutation({
    mutationFn: (question: string) => assistantApi.ask(question, turns),
    onSuccess: (data, question) => setTurns((current) => [...current, { role: 'user', content: question }, { role: 'assistant', content: data.answer }]),
  })
  return (
    <Card className="space-y-3">
      <h2 className="flex items-center gap-2 font-semibold text-primary-900"><Sparkles aria-hidden="true" className="size-5" />Assistant</h2>
      {!available ? (
        <FormAlert tone="info">{message}</FormAlert>
      ) : (
        <>
          <ol className="space-y-2" aria-live="polite">
            {turns.map((turn, index) => (
              <li key={index} className={turn.role === 'user' ? 'text-right' : ''}>
                <span className={`inline-block max-w-[90%] rounded-2xl px-3 py-2 text-sm ${turn.role === 'user' ? 'bg-primary-700 text-white' : 'bg-sand-100 text-ink'}`}>{turn.content}</span>
              </li>
            ))}
          </ol>
          <form className="space-y-2" onSubmit={(e) => { e.preventDefault(); const q = text.trim(); if (q) { setText(''); ask.mutate(q) } }}>
            <Field label="Votre question">{({ inputId }) => <TextArea id={inputId} rows={2} maxLength={1500} value={text} onChange={(e) => setText(e.target.value)} />}</Field>
            {ask.isError && <FormAlert tone="error">{errorMessage(ask.error)}</FormAlert>}
            <Button type="submit" disabled={ask.isPending || !text.trim()}>Envoyer</Button>
          </form>
          <p className="text-xs text-muted">Les réponses s’appuient sur les données publiques de la plateforme et peuvent contenir des erreurs : vérifiez avant d’agir.</p>
        </>
      )}
    </Card>
  )
}

function RecommendationsPanel() {
  const recs = useQuery({ queryKey: ['ai', 'recommendations'], queryFn: assistantApi.recommendations })
  if (recs.isPending) return <LoadingState />
  if (recs.isError) return <ErrorState error={recs.error} onRetry={() => recs.refetch()} />
  const data = recs.data
  return (
    <Card className="space-y-3">
      <h2 className="font-semibold text-primary-900">Recommandations pour vous</h2>
      <p className="text-sm text-muted">{data.reasons.join(' · ')}</p>
      <Cards title="Offres et missions" cards={data.jobs} />
      <Cards title="Formations" cards={data.trainings} />
      <Cards title="Annonces" cards={data.listings} />
      {data.jobs.length + data.trainings.length + data.listings.length === 0 && <p className="text-sm">Aucune publication à recommander pour le moment.</p>}
    </Card>
  )
}

export function AssistantPage() {
  const { t } = useT()
  const { status } = useAuth()
  const signedIn = status === 'authenticated'
  const ai = useQuery({ queryKey: ['ai', 'status'], queryFn: assistantApi.status })
  return (
    <Container className="max-w-3xl space-y-4 py-8">
      <div>
        <h1 className="text-2xl font-bold text-primary-900">{t('assistant.title')}</h1>
        <p className="mt-1 text-sm text-muted">{t('assistant.subtitle')}</p>
      </div>
      <SearchPanel transcription={Boolean(ai.data?.transcription) && signedIn} />
      {signedIn ? (
        <ChatPanel available={Boolean(ai.data?.assistant)} message={ai.data?.message || t('assistant.unavailable')} />
      ) : (
        <FormAlert tone="info">Connectez-vous pour utiliser l’assistant et obtenir des recommandations.</FormAlert>
      )}
      {signedIn && <RecommendationsPanel />}
    </Container>
  )
}
