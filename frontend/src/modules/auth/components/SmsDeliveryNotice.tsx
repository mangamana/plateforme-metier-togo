import { FlaskConical } from 'lucide-react'
import type { OtpDispatch } from '../../../types/auth'

/**
 * Informe honnêtement l'utilisateur du mode d'envoi.
 * En développement (fournisseur simulé), AUCUN SMS n'est envoyé : le code de test
 * n'est affiché que si le backend l'autorise (OTP_DEV_EXPOSE_CODE, jamais en production).
 */
export function SmsDeliveryNotice({ dispatch }: { dispatch: OtpDispatch | null | undefined }) {
  if (!dispatch) return null

  if (dispatch.delivery === 'sms') {
    return (
      <p role="status" className="text-sm text-muted">
        Un code a été envoyé par SMS au {dispatch.phone_number_masked}.
      </p>
    )
  }

  return (
    <div role="status" className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-ink">
      <p className="flex items-center gap-2 font-semibold text-warning">
        <FlaskConical aria-hidden="true" className="size-4" />
        Mode développement — aucun SMS n'a été envoyé
      </p>
      {dispatch.dev_code ? (
        <p className="mt-1">
          Code de test pour {dispatch.phone_number_masked} :{' '}
          <span className="font-mono text-base font-bold tracking-widest">{dispatch.dev_code}</span>
        </p>
      ) : (
        <p className="mt-1">L'affichage du code de test est désactivé (OTP_DEV_EXPOSE_CODE).</p>
      )}
    </div>
  )
}
