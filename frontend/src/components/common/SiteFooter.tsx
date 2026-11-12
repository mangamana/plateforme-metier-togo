import { Link } from 'react-router'
import { brand } from '../../config/brand'
import { paths } from '../../routes/paths'
import { Container } from '../ui/Container'
import { Logo, LogoFull } from './Logo'

const currentYear = new Date().getFullYear()
const footerLinkClass = 'text-base text-primary-100 hover:text-white hover:underline'

export function SiteFooter() {
  const { email, phone } = brand.contact
  const hasContact = Boolean(email || phone)

  return (
    <footer className="bg-primary-900 text-primary-100">
      <Container className="grid gap-10 py-12 sm:grid-cols-2 lg:grid-cols-4">
        <div className="space-y-3">
          <Logo inverted />
          {/* Cartouche blanc : le texte vert du logo n'est pas lisible sur le fond vert foncé. */}
          <div className="w-44 rounded-2xl bg-white p-3">
            <LogoFull />
          </div>
          <p className="text-sm leading-relaxed">
            Plateforme numérique dédiée aux métiers, aux compétences et aux opportunités professionnelles au Togo.
          </p>
          <p className="text-xs font-semibold tracking-wide text-accent-300">{brand.tagline}</p>
        </div>

        <div>
          <h2 className="mb-3 text-sm font-semibold text-white">Plateforme</h2>
          <ul className="space-y-2">
            <li>
              <Link to={{ pathname: paths.home, hash: '#presentation' }} className={footerLinkClass}>
                Présentation
              </Link>
            </li>
            <li>
              <Link to={paths.help} className={footerLinkClass}>
                Aide : comment ça marche ?
              </Link>
            </li>
            <li>
              <Link to={paths.terms} className={footerLinkClass}>
                Conditions d'utilisation
              </Link>
            </li>
            <li>
              <Link to={paths.privacy} className={footerLinkClass}>
                Confidentialité
              </Link>
            </li>
          </ul>
        </div>

        <div>
          <h2 className="mb-3 text-sm font-semibold text-white">Contact</h2>
          {hasContact ? (
            <ul className="space-y-2">
              {email && (
                <li>
                  <a href={`mailto:${email}`} className={footerLinkClass}>
                    {email}
                  </a>
                </li>
              )}
              {phone && (
                <li>
                  <a href={`tel:${phone.replace(/\s/g, '')}`} className={footerLinkClass}>
                    {phone}
                  </a>
                </li>
              )}
            </ul>
          ) : (
            <p className="text-sm">Les coordonnées de contact seront publiées prochainement.</p>
          )}
          {brand.socialLinks.length > 0 && (
            <ul className="mt-4 flex flex-wrap gap-3" aria-label="Réseaux sociaux">
              {brand.socialLinks.map((social) => (
                <li key={social.label}>
                  <a href={social.url} target="_blank" rel="noopener noreferrer" className={footerLinkClass}>
                    {social.label}
                  </a>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div>
          <h2 className="mb-3 text-sm font-semibold text-white">Technique</h2>
          <ul className="space-y-2">
            <li>
              <Link to={paths.systemStatus} className={footerLinkClass}>
                État du système
              </Link>
            </li>
            <li>
              <Link to={paths.apiDiagnostic} className={footerLinkClass}>
                Diagnostic de l'API
              </Link>
            </li>
          </ul>
        </div>
      </Container>
      <div className="border-t border-primary-800">
        <Container className="py-5 text-xs text-primary-200">
          © {currentYear} {brand.name} — version de développement.
        </Container>
      </div>
    </footer>
  )
}
