import { MapPinOff } from 'lucide-react'
import { useLocation } from 'react-router'
import { ButtonLink } from '../components/ui/Button'
import { Container } from '../components/ui/Container'
import { paths } from '../routes/paths'

export function NotFoundPage() {
  const { pathname } = useLocation()

  return (
    <Container className="flex flex-col items-center py-24 text-center">
      <span className="mb-6 inline-flex size-16 items-center justify-center rounded-2xl bg-accent-100 text-accent-700">
        <MapPinOff aria-hidden="true" className="size-8" />
      </span>
      <p className="text-sm font-semibold text-accent-700">Erreur 404</p>
      <h1 className="mt-2 text-3xl font-bold text-primary-900">Page introuvable</h1>
      <p className="mt-3 max-w-md text-muted">
        L'adresse <code className="rounded bg-sand-100 px-1.5 py-0.5 text-ink">{pathname}</code> ne correspond à
        aucune page de la plateforme.
      </p>
      <ButtonLink to={paths.home} className="mt-8" size="lg">
        Retour à l'accueil
      </ButtonLink>
    </Container>
  )
}
