import type {
  AppNotification,
  ChatMessage,
  ClientRequest,
  ConversationSummary,
  Proposal,
  ProRequest,
  Reputation,
} from '../types/services'

export const page = <T>(results: T[]) => ({ count: results.length, next: null, previous: null, results })

export const noReputation: Reputation = {
  average: null,
  count: 0,
  completed_jobs: 0,
  criteria: { quality: null, timeliness: null, communication: null, professionalism: null },
}

export function makeClientRequest(overrides: Partial<ClientRequest> = {}): ClientRequest {
  return {
    id: '11111111-1111-4111-8111-111111111111',
    title: 'Robe de cérémonie sur mesure',
    description: 'Je souhaite une robe en wax pour un mariage.',
    category: { id: 1, name: 'Textile et mode' },
    profession: { id: 3, name: 'Couturier / Couturière' },
    specialty: null,
    location: null,
    location_label: 'Maritime',
    location_text: '',
    address_details: '',
    budget_min: 20000,
    budget_max: 40000,
    desired_date: null,
    urgency: 'NORMAL',
    urgency_label: 'Normale',
    status: 'PUBLISHED',
    status_label: 'Publiée',
    published_at: '2026-10-31T08:00:00Z',
    expires_at: '2026-11-30T08:00:00Z',
    selected_at: null,
    started_at: null,
    completed_at: null,
    cancelled_at: null,
    cancel_reason: '',
    agreed_amount: null,
    provider: null,
    attachments: [],
    proposals_count: 0,
    conversations_count: 0,
    can_review: false,
    review_id: null,
    allowed_actions: ['edit', 'cancel'],
    created_at: '2026-10-31T08:00:00Z',
    updated_at: '2026-10-31T08:00:00Z',
    ...overrides,
  }
}

export function makeProRequest(overrides: Partial<ProRequest> = {}): ProRequest {
  const base = makeClientRequest()
  return {
    id: base.id,
    title: base.title,
    description: base.description,
    category: base.category,
    profession: base.profession,
    specialty: null,
    location_label: base.location_label,
    budget_min: base.budget_min,
    budget_max: base.budget_max,
    desired_date: null,
    urgency: 'NORMAL',
    urgency_label: 'Normale',
    status: 'PUBLISHED',
    status_label: 'Publiée',
    published_at: base.published_at,
    expires_at: base.expires_at,
    attachments: [],
    proposals_count: 0,
    allowed_actions: ['send_proposal'],
    created_at: base.created_at,
    client_name: 'Kofi A.',
    address_details: '',
    is_selected_provider: false,
    agreed_amount: null,
    my_proposal: null,
    ...overrides,
  }
}

export function makeProposal(overrides: Partial<Proposal> = {}): Proposal {
  return {
    id: '22222222-2222-4222-8222-222222222222',
    request: { id: '11111111-1111-4111-8111-111111111111', title: 'Robe de cérémonie sur mesure', status: 'PUBLISHED', client_id: '4f1c7a3e-0000-4000-8000-000000000001' },
    professional: {
      id: 'p1',
      slug: 'akouvi-couture',
      name: 'Akouvi K.',
      title: 'Couturière',
      profession: 'Couturier / Couturière',
      photo: null,
      location: 'Maritime',
      phone_verified: true,
      portfolio_count: 4,
      years_of_experience: 6,
      reputation: { ...noReputation, average: 4.5, count: 12, completed_jobs: 15 },
    },
    description: 'Je réalise la robe en 10 jours avec tissu fourni.',
    amount: 35000,
    delay_days: 10,
    available_from: null,
    conditions: '',
    valid_until: null,
    status: 'PENDING',
    status_label: 'En attente',
    has_attachment: false,
    attachment_name: '',
    decision_note: '',
    decided_at: null,
    allowed_actions: ['accept', 'reject'],
    conversation_id: null,
    created_at: '2026-10-31T09:00:00Z',
    updated_at: '2026-10-31T09:00:00Z',
    ...overrides,
  }
}

export function makeConversation(overrides: Partial<ConversationSummary> = {}): ConversationSummary {
  return {
    id: '33333333-3333-4333-8333-333333333333',
    request: { id: '11111111-1111-4111-8111-111111111111', title: 'Robe de cérémonie sur mesure', status: 'PUBLISHED', is_mine: true },
    other: { id: 'u2', name: 'Akouvi K.', slug: 'akouvi-couture', photo: null },
    last_message: { preview: 'Bonjour, je suis disponible.', created_at: '2026-10-31T10:00:00Z', is_mine: false },
    last_message_at: '2026-10-31T10:00:00Z',
    unread_count: 2,
    blocked_by_me: false,
    can_send: true,
    created_at: '2026-10-31T09:30:00Z',
    ...overrides,
  }
}

export function makeMessage(overrides: Partial<ChatMessage> = {}): ChatMessage {
  return {
    id: 'm1',
    kind: 'TEXT',
    body: 'Bonjour, je suis disponible.',
    is_mine: false,
    is_read: false,
    attachments: [],
    created_at: '2026-10-31T10:00:00Z',
    ...overrides,
  }
}

export function makeNotification(overrides: Partial<AppNotification> = {}): AppNotification {
  return {
    id: 1,
    type: 'PROPOSAL_RECEIVED',
    type_label: 'Nouvelle proposition',
    title: 'Nouvelle proposition reçue',
    body: 'Akouvi K. propose 35 000 FCFA.',
    target_url: '/mes-demandes/11111111-1111-4111-8111-111111111111',
    is_read: false,
    read_at: null,
    created_at: '2026-10-31T09:00:00Z',
    updated_at: '2026-10-31T09:00:00Z',
    ...overrides,
  }
}
