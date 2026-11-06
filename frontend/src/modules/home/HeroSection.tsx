import { Briefcase, GraduationCap, Handshake, Info, MapPin, Search, Sprout } from 'lucide-react'
import { Button, ButtonLink } from '../../components/ui/Button'
import { Container } from '../../components/ui/Container'
import { brand } from '../../config/brand'
import { useZodForm } from '../../hooks/useZodForm'
import { searchSchema, type SearchValues } from './searchSchema'

const pillars = [
  { label: 'Apprendre', text: 'Se former auprès des artisans et des centres.', icon: GraduationCap },
  { label: 'Travailler', text: 'Proposer ses services et trouver des missions.', icon: Briefcase },
  { label: 'Entreprendre', text: 'Développer son activité et sa clientèle.', icon: Sprout },
  { label: 'Transmettre', text: 'Partager son savoir-faire avec les apprenants.', icon: Handshake },
]

export function HeroSection() {
  const { register } = useZodForm<SearchValues>(searchSchema, { defaultValues: { query: '', location: '' } })

  return (
    <section className="relative overflow-hidden bg-primary-900 text-white">
      {/* Motif géométrique discret, purement décoratif */}
      <div
        aria-hidden="true"
        className="absolute inset-0 opacity-[0.07]"
        style={{
          backgroundImage:
            'repeating-linear-gradient(45deg, #fff 0 2px, transparent 2px 22px), repeating-linear-gradient(-45deg, #fff 0 2px, transparent 2px 22px)',
        }}
      />
      <Container className="relative grid gap-10 py-14 sm:py-20 lg:grid-cols-[1.25fr_1fr] lg:items-center">
        <div>
          <p className="mb-4 text-sm font-semibold tracking-wide text-accent-300">{brand.tagline}</p>
          <h1 className="text-3xl leading-tight font-bold text-balance sm:text-5xl">
            Le savoir-faire togolais mérite d'être vu.
          </h1>
          <p className="mt-5 max-w-xl text-lg text-primary-100">
            Trouvez un professionnel, développez vos compétences et découvrez de nouvelles opportunités.
          </p>

          <form
            role="search"
            aria-label="Rechercher un professionnel"
            className="mt-8 rounded-2xl bg-white p-3 text-ink shadow-lg"
            onSubmit={(event) => event.preventDefault()}
          >
            <div className="grid gap-2 sm:grid-cols-[1.4fr_1fr_auto]">
              <label className="flex items-center gap-2 rounded-xl border border-line px-3">
                <Search aria-hidden="true" className="size-5 text-muted" />
                <span className="sr-only">Métier ou service recherché</span>
                <input
                  {...register('query')}
                  placeholder="Métier ou service (ex. couturière)"
                  className="min-h-12 w-full bg-transparent outline-none placeholder:text-muted"
                />
              </label>
              <label className="flex items-center gap-2 rounded-xl border border-line px-3">
                <MapPin aria-hidden="true" className="size-5 text-muted" />
                <span className="sr-only">Localisation</span>
                <input
                  {...register('location')}
                  placeholder="Ville ou quartier"
                  className="min-h-12 w-full bg-transparent outline-none placeholder:text-muted"
                />
              </label>
              <Button type="submit" size="lg" disabled aria-describedby="search-availability">
                Rechercher
              </Button>
            </div>
            <p id="search-availability" className="mt-2 flex items-center gap-1.5 px-1 text-xs text-muted">
              <Info aria-hidden="true" className="size-3.5 shrink-0" />
              La recherche de professionnels n'est pas encore disponible : elle ouvrira avec le module Explorer.
            </p>
          </form>

          <div className="mt-6">
            <ButtonLink to={{ hash: '#categories' }} variant="accent" size="lg">
              Découvrir les métiers
            </ButtonLink>
          </div>
        </div>

        <ul className="grid grid-cols-2 gap-3">
          {pillars.map(({ label, text, icon: Icon }) => (
            <li key={label} className="rounded-2xl border border-white/10 bg-white/5 p-4">
              <Icon aria-hidden="true" className="mb-3 size-6 text-accent-400" />
              <p className="font-semibold">{label}</p>
              <p className="mt-1 text-sm text-primary-100">{text}</p>
            </li>
          ))}
        </ul>
      </Container>
    </section>
  )
}
