import { Briefcase, CircleHelp, GraduationCap, HandHeart, House, MessageSquare, Package, UserRound, Wrench, type LucideIcon } from 'lucide-react'
import { Link } from 'react-router'
import { paths } from '../../routes/paths'
import { useAuth } from '../auth/useAuth'

type Tile = { to: string; title: string; text: string; icon: LucideIcon; tone: string }

const MAIN: Tile[] = [
  { to: paths.explore, title: 'Trouver un artisan', text: 'Couturier, maçon, coiffeuse, mécanicien…', icon: Wrench, tone: 'bg-primary-100 text-primary-800' },
  { to: paths.jobs, title: 'Chercher du travail', text: 'Les emplois et les petites missions près de chez vous.', icon: Briefcase, tone: 'bg-accent-100 text-accent-800' },
  { to: paths.trainings, title: 'Apprendre un métier', text: 'Les formations et les centres qui forment.', icon: GraduationCap, tone: 'bg-primary-100 text-primary-800' },
  { to: paths.housing, title: 'Louer ou acheter une maison', text: 'Maisons, chambres, terrains : choisissez puis visitez.', icon: House, tone: 'bg-primary-100 text-primary-800' },
  { to: paths.domestic, title: 'Trouver une aide à domicile', text: 'Ménage, cuisine, enfants : appelez directement.', icon: HandHeart, tone: 'bg-accent-100 text-accent-800' },
  { to: paths.marketplace, title: 'Acheter, vendre ou louer du matériel', text: 'Du matériel et des outils entre membres.', icon: Package, tone: 'bg-primary-100 text-primary-800' },
]

const CONNECTED: Tile[] = [
  { to: paths.conversations, title: 'Mes messages', text: 'Lire et répondre à vos messages.', icon: MessageSquare, tone: 'bg-sand-200 text-ink' },
  { to: paths.dashboard, title: 'Mon espace', text: 'Mon profil, mes demandes et mes candidatures.', icon: UserRound, tone: 'bg-sand-200 text-ink' },
]

function TileLink({ tile }: { tile: Tile }) {
  const Icon = tile.icon
  return (
    <li>
      <Link
        to={tile.to}
        className="flex min-h-28 items-center gap-4 rounded-3xl border-2 border-line bg-white p-5 shadow-sm transition-colors hover:border-primary-500 hover:bg-primary-50 focus-visible:border-primary-600"
      >
        <span aria-hidden="true" className={`flex size-16 shrink-0 items-center justify-center rounded-2xl ${tile.tone}`}>
          <Icon className="size-9" />
        </span>
        <span>
          <span className="block text-xl font-bold text-primary-900">{tile.title}</span>
          <span className="mt-1 block text-base text-muted">{tile.text}</span>
        </span>
      </Link>
    </li>
  )
}

/** Accueil : quelques grandes tuiles, une action par tuile, des mots de tous les jours. */
export function ActionTiles() {
  const { status, user } = useAuth()
  const connected = status === 'authenticated' && user
  const tiles = connected ? [...MAIN, ...CONNECTED] : MAIN
  return (
    <section aria-labelledby="actions-title" className="bg-sand-50 py-8 sm:py-12">
      <div className="mx-auto w-full max-w-5xl px-4">
        <h1 id="actions-title" className="text-3xl leading-tight font-bold text-primary-900 sm:text-4xl">
          {connected ? `Bonjour ${user.first_name} !` : 'Bienvenue sur Artimets'}
        </h1>
        <p className="mt-2 text-xl text-ink">Que voulez-vous faire aujourd’hui ?</p>
        <ul className="mt-6 grid gap-4 sm:grid-cols-2">
          {tiles.map((tile) => (
            <TileLink key={tile.to} tile={tile} />
          ))}
        </ul>
        <p className="mt-6">
          <Link to={paths.help} className="inline-flex min-h-12 items-center gap-2 rounded-xl px-2 text-lg font-semibold text-primary-800 underline underline-offset-4">
            <CircleHelp aria-hidden="true" className="size-6" />
            Besoin d’aide ? Voir comment ça marche
          </Link>
        </p>
      </div>
    </section>
  )
}
