import { Bell, MessageSquare, UserRound } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link, NavLink } from 'react-router'
import { useAuth } from '../../modules/auth/useAuth'
import { useUnreadMessages, useUnreadNotifications } from '../../modules/messaging/api'
import { paths } from '../../routes/paths'
import { cn } from '../../utils/cn'
import { ButtonLink } from '../ui/Button'
import { Container } from '../ui/Container'
import { Logo } from './Logo'
import { TextSizeButton } from './TextSize'

const mainLinks = [
  { to: paths.home, label: 'Accueil', end: true },
  { to: paths.services, label: 'Services' },
  { to: paths.publish, label: 'Publier' },
  { to: paths.explore, label: 'Trouver un artisan' },
  { to: paths.trainings, label: 'Apprendre' },
  { to: paths.jobs, label: 'Chercher du travail' },
  { to: paths.housing, label: 'Logements' },
  { to: paths.domestic, label: 'Aide à domicile' },
  { to: paths.marketplace, label: 'Matériel' },
  { to: paths.help, label: 'Aide' },
]

function navLinkClass({ isActive }: { isActive: boolean }) {
  return cn(
    'rounded-lg px-3 py-2 text-base font-medium transition-colors',
    isActive ? 'bg-primary-50 text-primary-800' : 'text-muted hover:bg-sand-100 hover:text-ink',
  )
}

/** Icône d'en-tête avec pastille de compteur (messages / notifications non lus). */
function CounterLink({ to, label, count, children }: { to: string; label: string; count: number; children: ReactNode }) {
  return (
    <Link
      to={to}
      aria-label={count > 0 ? `${label} (${count} non lu${count > 1 ? 's' : ''})` : label}
      className="relative flex size-12 items-center justify-center rounded-xl text-primary-800 hover:bg-primary-50"
    >
      {children}
      {count > 0 && (
        <span
          aria-hidden="true"
          className="absolute right-0.5 top-0.5 inline-flex min-w-5 items-center justify-center rounded-full bg-accent-500 px-1 text-[11px] font-bold leading-5 text-ink"
        >
          {count > 99 ? '99+' : count}
        </span>
      )}
    </Link>
  )
}

function AccountActions() {
  const { status, user } = useAuth()
  const connected = status === 'authenticated'
  const unreadMessages = useUnreadMessages(connected)
  const unreadNotifications = useUnreadNotifications(connected)

  if (status === 'loading') return <span className="h-11 w-28" aria-hidden="true" />

  if (status === 'authenticated' && user) {
    return (
      <>
        <CounterLink to={paths.conversations} label="Messages" count={unreadMessages.data ?? 0}>
          <MessageSquare aria-hidden="true" className="size-5" />
        </CounterLink>
        <CounterLink to={paths.notifications} label="Notifications" count={unreadNotifications.data ?? 0}>
          <Bell aria-hidden="true" className="size-5" />
        </CounterLink>
        <ButtonLink to={paths.dashboard} size="md" className="whitespace-nowrap" aria-label={`Mon espace (${user.first_name})`}>
          <UserRound aria-hidden="true" className="size-4" />
          <span className="hidden sm:inline">Mon espace</span>
        </ButtonLink>
      </>
    )
  }

  return (
    <>
      <NavLink to={paths.login} className={(state) => cn(navLinkClass(state), 'hidden sm:inline-flex')}>
        Se connecter
      </NavLink>
      <ButtonLink to={paths.register} size="md" className="whitespace-nowrap">
        Créer mon compte
      </ButtonLink>
    </>
  )
}

export function SiteHeader() {
  return (
    <header className="sticky top-0 z-30 border-b border-line bg-sand-50/95 backdrop-blur">
      <Container className="flex min-h-16 flex-wrap items-center justify-between gap-x-4 gap-y-2 py-2">
        <Logo />

        <nav aria-label="Navigation principale" className="hidden items-center gap-1 lg:flex">
          {mainLinks.map((link) => (
            <NavLink key={link.to} to={link.to} end={link.end} className={navLinkClass}>
              {link.label}
            </NavLink>
          ))}
        </nav>

        <div className="flex items-center gap-2">
          <TextSizeButton />
          <AccountActions />
        </div>
      </Container>
    </header>
  )
}
