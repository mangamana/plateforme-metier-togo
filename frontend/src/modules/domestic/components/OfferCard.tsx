import { MessageCircle, Phone } from 'lucide-react'
import { Link } from 'react-router'
import { Badge } from '../../../components/ui/Badge'
import { ButtonLink } from '../../../components/ui/Button'
import type { DomesticOffer } from '../../../types/phase9'
import { useAuth } from '../../auth/useAuth'
import { prettyPhone } from '../phone'

/** Boutons d'appel : le numéro n'apparaît que pour un membre connecté dont le téléphone est vérifié. */
export function ContactButtons({ offer }: { offer: DomesticOffer }) {
  const { status, user } = useAuth()
  if (offer.phone_visible && offer.contact_phone) {
    const digits = offer.contact_phone.replace(/\D/g, '')
    return (
      <div className="space-y-2">
        <p className="text-2xl font-bold text-ink">{prettyPhone(offer.contact_phone)}</p>
        <div className="flex flex-wrap gap-2">
          <ButtonLink to={`tel:${offer.contact_phone}`} size="lg" reloadDocument>
            <Phone aria-hidden="true" className="size-5" />
            Appeler
          </ButtonLink>
          {offer.has_whatsapp && (
            <ButtonLink to={`https://wa.me/${digits}`} variant="accent" size="lg" target="_blank" rel="noopener noreferrer" reloadDocument>
              <MessageCircle aria-hidden="true" className="size-5" />
              WhatsApp
            </ButtonLink>
          )}
        </div>
      </div>
    )
  }
  return (
    <div className="space-y-2">
      <p className="text-xl font-semibold text-muted">{offer.phone_hint}</p>
      {status !== 'authenticated' ? (
        <ButtonLink to="/connexion" size="lg">Se connecter pour voir le numéro</ButtonLink>
      ) : !user?.phone_verified ? (
        <ButtonLink to="/verification-telephone" size="lg">Vérifier mon téléphone pour voir le numéro</ButtonLink>
      ) : null}
    </div>
  )
}

export function OfferCard({ offer }: { offer: DomesticOffer }) {
  return (
    <li className="space-y-3 rounded-3xl border-2 border-line bg-white p-5">
      <div className="flex flex-wrap items-center gap-1.5">
        <Badge tone={offer.provider_type === 'AGENCY' ? 'accent' : 'success'}>{offer.provider_label}</Badge>
        <Badge>{offer.availability_label}</Badge>
      </div>
      <h2 className="text-xl font-bold text-primary-900">
        <Link to={`/domestiques/${offer.id}`} className="hover:underline">{offer.display_name}</Link>
      </h2>
      <p className="text-lg">{offer.service_labels.join(' · ')}</p>
      <p className="text-base text-muted">
        {[offer.experience_years > 0 ? `${offer.experience_years} an${offer.experience_years > 1 ? 's' : ''} d’expérience` : '', offer.neighborhood, offer.location_label, offer.languages, offer.pay_label].filter(Boolean).join(' · ')}
      </p>
      <ContactButtons offer={offer} />
    </li>
  )
}
