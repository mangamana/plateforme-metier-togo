import { useMutation } from '@tanstack/react-query'
import { useNavigate } from 'react-router'
import { links } from '../services/links'
import { messagingApi } from './api'

/** Ouvre (ou retrouve) la conversation liée à une demande / une proposition, puis y accède. */
export function useStartConversation() {
  const navigate = useNavigate()
  return useMutation({
    mutationFn: ({ request, proposal }: { request: string; proposal?: string }) => messagingApi.start(request, proposal),
    onSuccess: (conversation) => navigate(links.conversation(conversation.id)),
  })
}
