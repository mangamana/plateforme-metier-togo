import { useMutation } from '@tanstack/react-query'
import { CircleAlert, CircleCheck, LogOut, Settings, ShieldCheck } from 'lucide-react'
import { useState } from 'react'
import { Badge } from '../../../components/ui/Badge'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { FormAlert } from '../../../components/ui/Form'
import { paths } from '../../../routes/paths'
import { ApiError } from '../../../services/api'
import type { RoleCode } from '../../../types/auth'
import { cn } from '../../../utils/cn'
import { authApi } from '../api'
import { RoleRequestPanel } from '../components/RoleRequestPanel'
import { formatPhone } from '../phone'
import { ROLE_SPACES } from '../roleSpaces'
import { useAuth } from '../useAuth'

const ACTIVE_SPACE_KEY = 'pmt_active_space'
// Rôles autorisés à créer une organisation (règle vérifiée par l'API).
const ORGANIZATION_ROLES: RoleCode[] = ['PROFESSIONAL', 'TRAINER', 'TRAINING_CENTER', 'RECRUITER']

function readActiveSpace(): string | null {
  try {
    return window.localStorage.getItem(ACTIVE_SPACE_KEY)
  } catch {
    return null
  }
}

export function DashboardPage() {
  const { user, logout, reloadUser } = useAuth()
  const [storedSpace, setStoredSpace] = useState<string | null>(readActiveSpace)
  const [loggingOut, setLoggingOut] = useState(false)

  const deactivate = useMutation({
    mutationFn: (code: RoleCode) => authApi.deactivateRole(code),
    onSuccess: () => reloadUser(),
  })

  if (!user) return null

  const roleCodes = user.roles.map((role) => role.code)
  const activeSpace = (roleCodes.includes(storedSpace as RoleCode) ? storedSpace : roleCodes[0]) as RoleCode | undefined
  const activeRole = user.roles.find((role) => role.code === activeSpace)

  const selectSpace = (code: RoleCode) => {
    setStoredSpace(code)
    try {
      window.localStorage.setItem(ACTIVE_SPACE_KEY, code) // préférence d'affichage uniquement
    } catch {
      // sans conséquence
    }
  }

  return (
    <Container className="space-y-6 py-10">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-sm font-medium text-accent-700">Mon espace</p>
          <h1 className="text-3xl font-bold text-primary-900">Bonjour {user.first_name || user.display_name} !</h1>
        </div>
        <div className="flex flex-wrap gap-2">
          <ButtonLink to={paths.account} variant="secondary">
            <Settings aria-hidden="true" className="size-4" />
            Gérer mon compte
          </ButtonLink>
          <ButtonLink to={paths.myVerifications} variant="secondary">
            Mes vérifications
          </ButtonLink>
          <Button
            variant="ghost"
            disabled={loggingOut}
            onClick={async () => {
              setLoggingOut(true)
              await logout()
            }}
          >
            <LogOut aria-hidden="true" className="size-4" />
            {loggingOut ? 'Déconnexion…' : 'Se déconnecter'}
          </Button>
        </div>
      </div>

      <Card>
        <h2 className="sr-only">Mes informations</h2>
        <dl className="grid gap-4 sm:grid-cols-3">
          <div>
            <dt className="text-sm text-muted">Nom</dt>
            <dd className="font-medium">
              {user.first_name} {user.last_name}
            </dd>
          </div>
          <div>
            <dt className="text-sm text-muted">Téléphone</dt>
            <dd className="font-medium">{formatPhone(user.phone_number)}</dd>
          </div>
          <div>
            <dt className="text-sm text-muted">Vérification du téléphone</dt>
            <dd className="mt-1">
              {user.phone_verified ? (
                <Badge tone="success" icon={<CircleCheck aria-hidden="true" className="size-3.5" />}>
                  Numéro vérifié
                </Badge>
              ) : (
                <span className="flex flex-wrap items-center gap-2">
                  <Badge tone="warning" icon={<CircleAlert aria-hidden="true" className="size-3.5" />}>
                    Non vérifié
                  </Badge>
                  <ButtonLink to={paths.phoneVerification} variant="ghost" className="min-h-8 px-2">
                    Vérifier mon numéro
                  </ButtonLink>
                </span>
              )}
            </dd>
          </div>
        </dl>
      </Card>

      {user.is_platform_admin && (
        <Card className="flex flex-col gap-3 border-primary-200 bg-primary-50 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-3">
            <ShieldCheck aria-hidden="true" className="mt-0.5 size-5 text-primary-700" />
            <div>
              <h2 className="font-semibold text-primary-900">Administration</h2>
              <p className="text-sm text-muted">Pilotez la plateforme : comptes, vérifications, modération et statistiques.</p>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <ButtonLink to={paths.admin}>Super Dashboard</ButtonLink>
            <ButtonLink to={paths.adminRoleRequests} variant="secondary">Demandes de rôle</ButtonLink>
          </div>
        </Card>
      )}

      <section aria-labelledby="spaces-title" className="space-y-3">
        <h2 id="spaces-title" className="text-lg font-semibold text-ink">
          Mes espaces
        </h2>
        {deactivate.isError && (
          <FormAlert tone="error">
            {deactivate.error instanceof ApiError ? deactivate.error.message : 'Désactivation impossible.'}
          </FormAlert>
        )}
        <div role="tablist" aria-label="Choisir mon espace actif" className="flex flex-wrap gap-2">
          {user.roles.map((role) => {
            const Icon = ROLE_SPACES[role.code].icon
            const selected = role.code === activeSpace
            return (
              <button
                key={role.code}
                type="button"
                role="tab"
                aria-selected={selected}
                onClick={() => selectSpace(role.code)}
                className={cn(
                  'inline-flex min-h-11 items-center gap-2 rounded-xl border px-4 text-sm font-medium',
                  selected
                    ? 'border-primary-700 bg-primary-700 text-white'
                    : 'border-line bg-white text-ink hover:bg-sand-100',
                )}
              >
                <Icon aria-hidden="true" className="size-4" />
                {role.name}
              </button>
            )
          })}
        </div>

        {activeRole && (
          <Card role="tabpanel" aria-label={ROLE_SPACES[activeRole.code].label}>
            <h3 className="text-lg font-semibold text-ink">{ROLE_SPACES[activeRole.code].label}</h3>
            <p className="mt-1 text-sm text-muted">
              Rôle actif depuis le {new Date(activeRole.granted_at).toLocaleDateString('fr-FR')}.
            </p>
            {ROLE_SPACES[activeRole.code].path && (
              <ButtonLink to={ROLE_SPACES[activeRole.code].path as string} className="mt-4">
                Ouvrir mon {ROLE_SPACES[activeRole.code].label.toLowerCase()}
              </ButtonLink>
            )}
            <FormAlert tone="info" className="mt-4">
              {ROLE_SPACES[activeRole.code].path ? 'Prochainement dans cet espace' : 'Les outils de cet espace sont en cours de développement'} :{' '}
              {ROLE_SPACES[activeRole.code].upcoming}
            </FormAlert>
            {activeRole.assignment_policy === 'SELF_SERVICE' && activeRole.code !== 'CLIENT' && (
              <Button
                variant="ghost"
                className="mt-3"
                disabled={deactivate.isPending}
                onClick={() => {
                  if (window.confirm(`Désactiver le rôle « ${activeRole.name} » ? Vous pourrez le réactiver plus tard.`)) {
                    deactivate.mutate(activeRole.code)
                  }
                }}
              >
                Désactiver ce rôle
              </Button>
            )}
          </Card>
        )}
      </section>

      {user.roles.some((role) => ORGANIZATION_ROLES.includes(role.code)) && (
        <Card className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="font-semibold">Mon organisation</h2>
            <p className="text-sm text-muted">Atelier, entreprise, centre de formation, association ou coopérative.</p>
          </div>
          <ButtonLink to={paths.organization} variant="secondary">
            Gérer mon organisation
          </ButtonLink>
        </Card>
      )}

      <RoleRequestPanel />
    </Container>
  )
}
