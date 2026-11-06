import { BadgeCheck, Images, MessageSquareText } from 'lucide-react'
import { ButtonLink } from '../../components/ui/Button'
import { Container } from '../../components/ui/Container'
import { paths } from '../../routes/paths'

const advantages = [
  { text: 'Un profil public et un portfolio de vos réalisations', icon: Images },
  { text: 'Des demandes de clients et des devis suivis', icon: MessageSquareText },
  { text: 'Une vérification progressive qui renforce la confiance', icon: BadgeCheck },
]

export function JoinSection() {
  return (
    <section aria-labelledby="join-title" className="py-16">
      <Container>
        <div className="grid gap-8 rounded-3xl bg-accent-100 p-8 sm:p-12 lg:grid-cols-[1.3fr_1fr] lg:items-center">
          <div>
            <h2 id="join-title" className="text-2xl font-bold text-primary-900 sm:text-3xl">
              Artisans et professionnels, rejoignez la plateforme
            </h2>
            <p className="mt-3 text-ink">
              Faites connaître votre savoir-faire, recevez des demandes et transmettez votre métier aux plus jeunes.
            </p>
            <ul className="mt-6 space-y-3">
              {advantages.map(({ text, icon: Icon }) => (
                <li key={text} className="flex items-start gap-3">
                  <Icon aria-hidden="true" className="mt-0.5 size-5 shrink-0 text-primary-700" />
                  <span>{text}</span>
                </li>
              ))}
            </ul>
          </div>
          <div className="flex flex-col gap-3 sm:flex-row lg:flex-col lg:items-stretch">
            <ButtonLink to={paths.register} size="lg">
              Créer mon profil professionnel
            </ButtonLink>
            <ButtonLink to={paths.login} variant="secondary" size="lg">
              J'ai déjà un compte
            </ButtonLink>
          </div>
        </div>
      </Container>
    </section>
  )
}
