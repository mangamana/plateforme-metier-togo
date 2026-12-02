import { CirclePlus, House, LayoutGrid, MessageSquare, UserRound } from 'lucide-react'
import { NavLink } from 'react-router'
import { paths } from '../../routes/paths'
import { cn } from '../../utils/cn'

/** Navigation mobile à cinq entrées : le fil, tous les services, publier, les messages et mon espace. */
const items = [
  { to: paths.home, label: 'Accueil', icon: House, end: true },
  { to: paths.services, label: 'Services', icon: LayoutGrid },
  { to: paths.publish, label: 'Publier', icon: CirclePlus },
  { to: paths.conversations, label: 'Messages', icon: MessageSquare },
  // « Mon espace » mène à l'espace personnel (connexion demandée si nécessaire).
  { to: paths.profile, label: 'Profil', icon: UserRound },
]

export function MobileBottomNav({ dark = false }: { dark?: boolean }) {
  return (
    <nav
      aria-label="Navigation mobile"
      className={cn(
        'fixed inset-x-0 bottom-0 z-30 border-t pb-[env(safe-area-inset-bottom)]',
        dark ? 'border-white/15 bg-black' : 'border-line bg-white lg:hidden',
      )}
    >
      <ul className="mx-auto grid max-w-lg grid-cols-5">
        {items.map(({ to, label, icon: Icon, end }) => (
          <li key={to}>
            <NavLink
              to={to}
              end={end}
              className={({ isActive }) =>
                cn(
                  'flex min-h-16 flex-col items-center justify-center gap-0.5 text-xs font-semibold',
                  dark ? (isActive ? 'text-white' : 'text-white/65') : isActive ? 'text-primary-700' : 'text-muted',
                )
              }
            >
              {({ isActive }) => (
                <>
                  <Icon aria-hidden="true" className="size-6" strokeWidth={isActive ? 2.4 : 1.8} />
                  <span>{label}</span>
                </>
              )}
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  )
}
