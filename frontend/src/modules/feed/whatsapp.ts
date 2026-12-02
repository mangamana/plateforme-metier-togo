/** Lien qui ouvre directement une discussion WhatsApp avec ce numéro. */
export function whatsappLink(phone: string): string {
  const message = 'Bonjour, j’ai vu vos réalisations sur Artimets.'
  return `https://wa.me/${phone.replace(/\D/g, '')}?text=${encodeURIComponent(message)}`
}
