import {
  BadgeCheck, BookOpen, Clapperboard, Briefcase, Building2, ClipboardList, CreditCard, Flag, Gauge, HandHeart, History, House, Layers, Menu, Package, Receipt,
  Settings, ShieldCheck, Siren, Tags, Users, X,
} from 'lucide-react'
import { useState } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router'
import { LogoMark } from '../../components/common/Logo'
import { Button } from '../../components/ui/Button'
import { TextInput } from '../../components/ui/Form'
import { cn } from '../../utils/cn'
import { useAuth } from '../auth/useAuth'

const NAV = [
  { to: '/admin-dashboard', label: 'Tableau de bord', icon: Gauge, end: true },
  { to: '/admin-dashboard/users', label: 'Utilisateurs', icon: Users },
  { to: '/admin-dashboard/roles', label: 'Rôles', icon: ShieldCheck },
  { to: '/admin-dashboard/verifications', label: 'Vérifications', icon: BadgeCheck },
  { to: '/admin-dashboard/organizations', label: 'Organisations', icon: Building2 },
  { to: '/admin-dashboard/moderation', label: 'Modération', icon: ClipboardList },
  { to: '/admin-dashboard/reports', label: 'Signalements', icon: Flag },
  { to: '/admin-dashboard/categories', label: 'Référentiels', icon: Tags },
  { to: '/admin-dashboard/trainings', label: 'Formations', icon: BookOpen },
  { to: '/admin-dashboard/jobs', label: 'Offres d’emploi', icon: Briefcase },
  { to: '/admin-dashboard/missions', label: 'Missions', icon: Siren },
  { to: '/admin-dashboard/marketplace', label: 'Marketplace', icon: Package },
  { to: '/admin-dashboard/housing', label: 'Logements', icon: House },
  { to: '/admin-dashboard/domestic', label: 'Aide à domicile', icon: HandHeart },
  { to: '/admin-dashboard/posts', label: 'Publications du fil', icon: Clapperboard },
  { to: '/admin-dashboard/plans', label: 'Abonnements', icon: CreditCard },
  { to: '/admin-dashboard/transactions', label: 'Transactions', icon: Receipt },
  { to: '/admin-dashboard/audit-logs', label: 'Journal d’audit', icon: History },
  { to: '/admin-dashboard/settings', label: 'Paramètres', icon: Settings },
]

/** Navigation latérale du Super Dashboard (distinct de Django Admin, qui reste disponible pour les opérations techniques). */
export function AdminLayout() {
  const [open, setOpen] = useState(false)
  const [search, setSearch] = useState('')
  const navigate = useNavigate()
  const { user } = useAuth()

  const submit = (event: React.FormEvent) => {
    event.preventDefault()
    if (search.trim()) navigate(`/admin-dashboard/users?q=${encodeURIComponent(search.trim())}`)
  }

  return (
    <div className="mx-auto flex w-full max-w-[90rem] flex-col lg:flex-row">
      <div className="flex items-center justify-between border-b border-line bg-white px-4 py-2 lg:hidden">
        <span className="flex items-center gap-2 font-semibold text-primary-900"><LogoMark className="size-7" />Administration</span>
        <Button variant="secondary" aria-expanded={open} aria-controls="admin-nav" onClick={() => setOpen(!open)}>
          {open ? <X aria-hidden="true" className="size-4" /> : <Menu aria-hidden="true" className="size-4" />}
          Menu
        </Button>
      </div>
      <aside id="admin-nav" className={cn('shrink-0 border-line bg-white lg:block lg:w-64 lg:border-r', open ? 'block' : 'hidden')}>
        <div className="space-y-4 p-4 lg:sticky lg:top-16">
          <p className="hidden items-center gap-2 text-sm font-semibold text-primary-900 lg:flex">
            <Layers aria-hidden="true" className="size-4" />
            Super Dashboard
          </p>
          <form onSubmit={submit} role="search" aria-label="Recherche globale">
            <TextInput type="search" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Chercher un utilisateur…" aria-label="Rechercher un utilisateur" />
          </form>
          <nav aria-label="Administration">
            <ul className="space-y-0.5">
              {NAV.map(({ to, label, icon: Icon, end }) => (
                <li key={to}>
                  <NavLink
                    to={to}
                    end={end}
                    onClick={() => setOpen(false)}
                    className={({ isActive }) =>
                      cn('flex min-h-11 items-center gap-2 rounded-xl px-3 text-sm font-medium', isActive ? 'bg-primary-50 text-primary-800' : 'text-muted hover:bg-sand-100 hover:text-ink')
                    }
                  >
                    <Icon aria-hidden="true" className="size-4" />
                    {label}
                  </NavLink>
                </li>
              ))}
            </ul>
          </nav>
          <p className="text-xs text-muted">
            Connecté : {user?.first_name} {user?.is_platform_admin ? '' : ''}
            {user?.roles.some((r) => r.code === 'ADMIN') ? '(administrateur)' : ''}
          </p>
        </div>
      </aside>
      <main className="min-w-0 flex-1 p-4 sm:p-6">
        <Outlet />
      </main>
    </div>
  )
}
