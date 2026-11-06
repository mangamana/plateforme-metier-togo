import { Hourglass } from 'lucide-react'
import { Badge } from '../components/ui/Badge'
import { ButtonLink } from '../components/ui/Button'
import { Container } from '../components/ui/Container'
import { paths } from '../routes/paths'

export type ComingSoonContent = {
  title: string
  description: string
  features: string[]
}

/**
 * Page affichée pour les modules non encore livrés.
 * Elle indique honnêtement ce qui arrive, au lieu d'un lien mort ou d'une fausse fonctionnalité.
 */
export function ComingSoonPage({ title, description, features }: ComingSoonContent) {
  return (
    <Container className="max-w-3xl py-16 sm:py-24">
      <Badge tone="accent" icon={<Hourglass aria-hidden="true" className="size-3.5" />}>
        Bientôt disponible
      </Badge>
      <h1 className="mt-4 text-3xl font-bold text-primary-900">{title}</h1>
      <p className="mt-3 text-lg text-muted">{description}</p>

      {features.length > 0 && (
        <div className="mt-8 rounded-2xl border border-line bg-white p-6">
          <h2 className="font-semibold text-ink">Ce que vous pourrez faire</h2>
          <ul className="mt-3 list-disc space-y-1.5 pl-5 text-muted">
            {features.map((feature) => (
              <li key={feature}>{feature}</li>
            ))}
          </ul>
        </div>
      )}

      <ButtonLink to={paths.home} variant="secondary" className="mt-8">
        Retour à l'accueil
      </ButtonLink>
    </Container>
  )
}
