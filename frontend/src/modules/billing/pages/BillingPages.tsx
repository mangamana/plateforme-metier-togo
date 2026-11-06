import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Receipt } from 'lucide-react'
import { useState } from 'react'
import { ErrorState, LoadingState, EmptyState } from '../../../components/common/EmptyState'
import { Badge } from '../../../components/ui/Badge'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { Checkbox, FormAlert } from '../../../components/ui/Form'
import { useT } from '../../../i18n/context'
import type { PaymentStatus, Transaction } from '../../../types/phase8'
import { errorMessage } from '../../../utils/errors'
import { formatDate, formatXof } from '../../../utils/format'
import { useAuth } from '../../auth/useAuth'
import { billingApi } from '../api'

/** Bandeau honnête sur l'état des paiements : jamais de transaction simulée présentée comme réelle. */
function PaymentNotice({ status }: { status: PaymentStatus | undefined }) {
  const { t } = useT()
  if (!status) return null
  if (status.test_mode) return <FormAlert tone="info">{t('billing.testMode')}</FormAlert>
  if (!status.enabled) return <FormAlert tone="info">{t('billing.disabled')}</FormAlert>
  return null
}

const newKey = () => (typeof crypto !== 'undefined' && 'randomUUID' in crypto ? crypto.randomUUID() : String(Date.now()))

function TransactionBadge({ tx }: { tx: Transaction }) {
  return (
    <span className="inline-flex gap-1.5">
      <Badge tone={tx.status === 'SUCCEEDED' ? 'success' : tx.status === 'PENDING' ? 'warning' : 'danger'}>{tx.status_label}</Badge>
      {tx.is_test && <Badge tone="warning">TEST</Badge>}
    </span>
  )
}

export function SubscriptionsPage() {
  const { t } = useT()
  const { status } = useAuth()
  const signedIn = status === 'authenticated'
  const queryClient = useQueryClient()
  const payment = useQuery({ queryKey: ['billing', 'status'], queryFn: billingApi.status })
  const plans = useQuery({ queryKey: ['billing', 'plans'], queryFn: billingApi.plans })
  const mine = useQuery({ queryKey: ['billing', 'subscription'], queryFn: billingApi.subscription, enabled: signedIn })
  const [pending, setPending] = useState<Transaction | null>(null)
  const refresh = () => queryClient.invalidateQueries({ queryKey: ['billing'] })
  const subscribe = useMutation({
    mutationFn: (plan: string) => billingApi.subscribe(plan, newKey()),
    onSuccess: (data) => {
      setPending(data.transaction)
      return refresh()
    },
  })
  const confirm = useMutation({
    mutationFn: ({ id, outcome }: { id: string; outcome: 'succeeded' | 'failed' }) => billingApi.testConfirm(id, outcome),
    onSuccess: () => {
      setPending(null)
      return refresh()
    },
  })
  const renew = useMutation({ mutationFn: billingApi.setAutoRenew, onSuccess: refresh })
  const current = mine.data?.current

  return (
    <Container className="max-w-4xl space-y-5 py-8">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <h1 className="text-2xl font-bold text-primary-900">{t('billing.title')}</h1>
        {signedIn && <ButtonLink to="/transactions" variant="secondary">Mes transactions</ButtonLink>}
      </div>
      <PaymentNotice status={payment.data} />
      {current && (
        <Card className="space-y-2">
          <h2 className="font-semibold text-primary-900">Votre abonnement</h2>
          <p>{current.plan.name} — actif jusqu’au {formatDate(current.ends_at)} {current.is_test && <Badge tone="warning">TEST</Badge>}</p>
          <Checkbox label="Me rappeler avant l’échéance pour renouveler" checked={current.auto_renew} onChange={(e) => renew.mutate(e.target.checked)} />
          <p className="text-xs text-muted">Le renouvellement ne débite jamais automatiquement : vous confirmez chaque paiement.</p>
        </Card>
      )}
      {pending && payment.data?.test_mode && (
        <Card className="space-y-2 border-warning">
          <p className="font-medium">Paiement de test {pending.reference} : {formatXof(pending.amount)}</p>
          <p className="text-sm text-muted">{t('billing.testMode')}</p>
          <div className="flex gap-2">
            <Button onClick={() => confirm.mutate({ id: pending.id, outcome: 'succeeded' })} disabled={confirm.isPending}>Simuler un paiement réussi</Button>
            <Button variant="secondary" onClick={() => confirm.mutate({ id: pending.id, outcome: 'failed' })} disabled={confirm.isPending}>Simuler un échec</Button>
          </div>
        </Card>
      )}
      {pending && !payment.data?.test_mode && <FormAlert tone="info">Transaction {pending.reference} en attente de confirmation du prestataire de paiement.</FormAlert>}
      {(subscribe.isError || confirm.isError) && <FormAlert tone="error">{errorMessage(subscribe.error ?? confirm.error)}</FormAlert>}
      {plans.isPending && <LoadingState />}
      {plans.isError && <ErrorState error={plans.error} onRetry={() => plans.refetch()} />}
      <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {plans.data?.map((plan) => {
          const isCurrent = current?.plan.code === plan.code
          const payable = plan.price === 0 || payment.data?.enabled
          return (
            <li key={plan.code}>
              <Card className="flex h-full flex-col gap-2">
                <h2 className="text-lg font-semibold text-primary-900">{plan.name}</h2>
                <p className="text-2xl font-bold">{plan.price === 0 ? 'Gratuit' : formatXof(plan.price)}</p>
                <p className="text-xs text-muted">{plan.price === 0 ? 'Sans limite de durée' : `pour ${plan.duration_days} jours`}</p>
                {plan.description && <p className="text-sm">{plan.description}</p>}
                <ul className="list-disc pl-5 text-sm">{plan.feature_list.map((f) => <li key={f}>{f}</li>)}</ul>
                <div className="mt-auto pt-2">
                  {!signedIn ? (
                    <ButtonLink to="/connexion">Se connecter</ButtonLink>
                  ) : (
                    <Button onClick={() => subscribe.mutate(plan.code)} disabled={!payable || subscribe.isPending || (isCurrent && plan.price === 0)}>
                      {isCurrent ? 'Renouveler' : 'Choisir cette formule'}
                    </Button>
                  )}
                  {signedIn && !payable && <p className="mt-1 text-xs text-muted">Paiement indisponible pour le moment.</p>}
                </div>
              </Card>
            </li>
          )
        })}
      </ul>
    </Container>
  )
}

export function TransactionsPage() {
  const list = useQuery({ queryKey: ['billing', 'transactions'], queryFn: billingApi.transactions })
  return (
    <Container className="max-w-3xl space-y-4 py-8">
      <h1 className="text-2xl font-bold text-primary-900">Mes transactions</h1>
      {list.isPending && <LoadingState />}
      {list.isError && <ErrorState error={list.error} onRetry={() => list.refetch()} />}
      {list.data?.count === 0 && <EmptyState icon={Receipt} title="Aucune transaction">Vos paiements apparaîtront ici. Aucune carte ni code secret n’est jamais enregistré par la plateforme.</EmptyState>}
      <ul className="space-y-2">
        {list.data?.results.map((tx) => (
          <li key={tx.id}>
            <Card className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="font-medium">{tx.plan_name} — {formatXof(tx.amount)}</p>
                <p className="text-xs text-muted">Réf. {tx.reference} · {formatDate(tx.created_at)}</p>
                {tx.failure_reason && <p className="text-xs text-danger">{tx.failure_reason}</p>}
              </div>
              <TransactionBadge tx={tx} />
            </Card>
          </li>
        ))}
      </ul>
    </Container>
  )
}
