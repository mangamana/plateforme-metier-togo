import { Briefcase, Compass, GraduationCap, House, UserRound } from 'lucide-react'
import { NavLink } from 'react-router'
import { paths } from '../../routes/paths'
import { cn } from '../../utils/cn'

/** Navigation mobile à cinq entrées (cahier des charges § 10.1). */
const items = [
  { to: paths.home, label: 'Accueil', icon: House, end: true },
  { to: paths.explore, label: 'Explorer', icon: Compass },
  { to: paths.trainings, label: 'Formation', icon: GraduationCap },
  { to: paths.jobs, label: 'Emploi', icon: Briefcase },
  // « Profil » mène à l'espace personnel (connexion demandée si nécessaire).
  { to: paths.dashboard, label: 'Profil', icon: UserRound },
]

export function MobileBottomNav() {
  return (
    <nav
      aria-label="Navigation mobile"
      className="fixed inset-x-0 bottom-0 z-30 border-t border-line bg-white pb-[env(safe-area-inset-bottom)] lg:hidden"
    >
      <ul className="grid grid-cols-5">
        {items.map(({ to, label, icon: Icon, end }) => (
          <li key={to}>
            <NavLink
              to={to}
              end={end}
              className={({ isActive }) =>
                cn(
                  'flex min-h-14 flex-col items-center justify-center gap-0.5 text-[11px] font-medium',
                  isActive ? 'text-primary-700' : 'text-muted',
                )
              }
            >
              {({ isActive }) => (
                <>
                  <Icon aria-hidden="true" className="size-5" strokeWidth={isActive ? 2.4 : 1.8} />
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
