import { ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { paths } from '../../../routes/paths'
import { ProfessionalGate } from '../components/ProfessionalGate'
import { SkillsManager } from '../components/SkillsManager'

export function SkillsPage() {
  return (
    <ProfessionalGate>
      {(profile) => (
        <Container className="max-w-3xl space-y-6 py-8">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="text-sm font-medium text-accent-700">Espace professionnel</p>
              <h1 className="text-2xl font-bold text-primary-900">Mes compétences</h1>
            </div>
            <ButtonLink to={paths.professionalSpace} variant="ghost">
              Retour
            </ButtonLink>
          </div>
          <Card>
            <SkillsManager professionId={profile.main_profession?.id} />
          </Card>
        </Container>
      )}
    </ProfessionalGate>
  )
}
