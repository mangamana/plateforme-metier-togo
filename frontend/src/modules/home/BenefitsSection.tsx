import { Briefcase, GraduationCap, Search } from 'lucide-react'
import { Container } from '../../components/ui/Container'

const benefits = [
  {
    title: 'Trouver un professionnel',
    text: 'Recherchez par métier et par quartier, consultez les réalisations et les avis, puis demandez un devis.',
    icon: Search,
  },
  {
    title: 'Apprendre un métier',
    text: 'Découvrez les formations proposées par les artisans et les centres, et suivez votre progression.',
    icon: GraduationCap,
  },
  {
    title: 'Trouver une opportunité',
    text: 'Accédez aux offres d’emploi, aux stages et aux missions temporaires près de chez vous.',
    icon: Briefcase,
  },
]

export function BenefitsSection() {
  return (
    <section id="presentation" aria-labelledby="presentation-title" className="scroll-mt-20 bg-white py-16">
      <Container>
        <h2 id="presentation-title" className="text-2xl font-bold text-primary-900 sm:text-3xl">
          Une plateforme, trois façons d'avancer
        </h2>
        <p className="mt-2 max-w-2xl text-muted">
          Plus qu'un annuaire : un espace pour accompagner chaque parcours professionnel, de l'apprentissage à la
          transmission.
        </p>
        <ul className="mt-10 grid gap-6 md:grid-cols-3">
          {benefits.map(({ title, text, icon: Icon }) => (
            <li key={title} className="rounded-2xl bg-sand-50 p-6">
              <span className="mb-4 inline-flex size-12 items-center justify-center rounded-xl bg-accent-100 text-accent-700">
                <Icon aria-hidden="true" className="size-6" />
              </span>
              <h3 className="text-lg font-semibold text-ink">{title}</h3>
              <p className="mt-2 text-muted">{text}</p>
            </li>
          ))}
        </ul>
      </Container>
    </section>
  )
}
