/** API Abonnements et paiements (/api/v1/billing/…). Le montant est toujours fixé par le serveur. */
import { apiClient } from '../../services/api'
import type { Page, PaymentStatus, Plan, Subscription, Transaction } from '../../types/phase8'

export const billingApi = {
  status: () => apiClient.get<PaymentStatus>('/billing/status/').then((r) => r.data),
  plans: () => apiClient.get<Plan[]>('/billing/plans/').then((r) => r.data),
  subscription: () =>
    apiClient.get<{ current: Subscription | null; history: Subscription[] }>('/billing/subscription/').then((r) => r.data),
  setAutoRenew: (auto_renew: boolean) => apiClient.patch<Subscription>('/billing/subscription/', { auto_renew }).then((r) => r.data),
  subscribe: (plan: string, idempotencyKey: string) =>
    apiClient
      .post<{ transaction: Transaction | null; subscription: Subscription | null }>(
        '/billing/subscribe/',
        { plan },
        { headers: { 'Idempotency-Key': idempotencyKey } },
      )
      .then((r) => r.data),
  transactions: () => apiClient.get<Page<Transaction>>('/billing/transactions/').then((r) => r.data),
  testConfirm: (id: string, outcome: 'succeeded' | 'failed') =>
    apiClient.post<Transaction>(`/billing/transactions/${id}/test-confirm/`, { outcome }).then((r) => r.data),
}
