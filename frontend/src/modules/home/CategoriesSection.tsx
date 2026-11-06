import { FlaskConical } from 'lucide-react'
import { Badge } from '../../components/ui/Badge'
import { Container } from '../../components/ui/Container'
import { demoCategories } from './demoCategories'

export function CategoriesSection() {
  return (
    <section id="categories" aria-labelledby="categories-title" className="scroll-mt-20 py-16">
      <Container>
        <div className="mb-8 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h2 id="categories-title" className="text-2xl font-bold text-primary-900 sm:text-3xl">
              Des métiers dans tous les secteurs
            </h2>
            <p className="mt-2 max-w-2xl text-muted">
              Artisanat, agriculture, bâtiment, beauté, réparation… La plateforme couvre l'ensemble des savoir-faire
              présents au Togo.
            </p>
          </div>
          <Badge tone="warning" className="self-start sm:self-auto" icon={<FlaskConical aria-hidden="true" className="size-3.5" />}>
            Données de démonstration
          </Badge>
        </div>

        <ul className="grid grid-cols-2 gap-3 sm:gap-4 md:grid-cols-4">
          {demoCategories.map(({ slug, name, examples, icon: Icon }) => (
            <li key={slug} className="rounded-2xl border border-line bg-white p-4 sm:p-5" data-demo="true">
              <span className="mb-3 inline-flex size-11 items-center justify-center rounded-xl bg-primary-50 text-primary-700">
                <Icon aria-hidden="true" className="size-6" />
              </span>
              <h3 className="font-semibold text-ink">{name}</h3>
              <p className="mt-1 text-sm text-muted">{examples}</p>
            </li>
          ))}
        </ul>

        <p className="mt-4 text-sm text-muted">
          Liste provisoire : les catégories et métiers seront gérés par l'administration et chargés depuis la
          plateforme.
        </p>
      </Container>
    </section>
  )
}
