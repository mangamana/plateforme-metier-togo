/**
 * Configuration centralisée de l'identité de la plateforme.
 *
 * Le nom est lu depuis VITE_PLATFORM_NAME (défaut : Artimets) ; le logo se remplace dans public/.
 * Les coordonnées et réseaux sociaux restent vides tant qu'ils ne sont pas
 * configurés ; l'interface n'affiche alors rien (aucune donnée inventée).
 * En phase 2, ces valeurs seront complétées par l'API (/platform/config/).
 */

const env = import.meta.env

function clean(value: string | undefined): string {
  return (value ?? '').trim()
}

export type SocialLink = { label: string; url: string }

const socialCandidates: SocialLink[] = [
  { label: 'Facebook', url: clean(env.VITE_SOCIAL_FACEBOOK_URL) },
  { label: 'Instagram', url: clean(env.VITE_SOCIAL_INSTAGRAM_URL) },
  { label: 'LinkedIn', url: clean(env.VITE_SOCIAL_LINKEDIN_URL) },
  { label: 'WhatsApp', url: clean(env.VITE_SOCIAL_WHATSAPP_URL) },
]

export const brand = {
  name: clean(env.VITE_PLATFORM_NAME) || 'Artimets',
  shortName: 'Artimets',
  /** Signature de marque (logo). */
  signature: 'Connecter • Valoriser • Faire Grandir les Talents',
  logo: '/logo.webp',
  logoMark: '/logo-mark.webp',
  tagline: 'Apprendre • Travailler • Entreprendre • Transmettre',
  contact: {
    email: clean(env.VITE_CONTACT_EMAIL),
    phone: clean(env.VITE_CONTACT_PHONE),
  },
  socialLinks: socialCandidates.filter((link) => link.url.startsWith('https://')),
} as const
