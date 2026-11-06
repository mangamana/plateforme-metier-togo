import { ArrowLeft, ArrowRight } from 'lucide-react'
import { useSearchParams } from 'react-router'
import { Button, ButtonLink } from '../../../components/ui/Button'
import { Card } from '../../../components/ui/Card'
import { Container } from '../../../components/ui/Container'
import { FormAlert } from '../../../components/ui/Form'
import { ProgressBar } from '../../../components/ui/ProgressBar'
import { paths } from '../../../routes/paths'
import type { ProfessionalProfile } from '../../../types/profile'
import { cn } from '../../../utils/cn'
import { BackgroundManager } from '../components/BackgroundManager'
import { LanguagesManager } from '../components/LanguagesManager'
import { ProfessionalGate } from '../components/ProfessionalGate'
import { SkillsManager } from '../components/SkillsManager'
import { AvailabilityStep } from '../steps/AvailabilityStep'
import { GeneralStep } from '../steps/GeneralStep'
import { LocationStep } from '../steps/LocationStep'
import { PreviewStep } from '../steps/PreviewStep'
import { ProfessionStep } from '../steps/ProfessionStep'

const STEPS = [
  { title: 'Informations générales', intro: 'Présentez-vous en quelques mots. Tout peut être complété plus tard.' },
  { title: 'Métier et spécialités', intro: 'Choisissez votre métier principal dans la liste officielle de la plateforme.' },
  { title: 'Compétences', intro: 'Ajoutez les compétences que vous maîtrisez et votre niveau.' },
  { title: 'Expérience et qualifications', intro: 'Votre parcours et vos formations (diplômes, certificats, apprentissage).' },
  { title: 'Langues', intro: 'Les langues dans lesquelles vous pouvez travailler avec vos clients.' },
  { title: 'Localisation', intro: 'Où vous travaillez et jusqu’où vous vous déplacez. Votre adresse précise reste privée.' },
  { title: 'Disponibilité et tarifs', intro: 'Votre disponibilité et, si vous le souhaitez, des prix indicatifs.' },
  { title: 'Prévisualisation et publication', intro: 'Vérifiez votre profil puis publiez-le.' },
]

function StepContent({ step, profile, next }: { step: number; profile: ProfessionalProfile; next: () => void }) {
  const saved = () => next()
  switch (step) {
    case 1:
      return <GeneralStep profile={profile} onSaved={saved} />
    case 2:
      return <ProfessionStep profile={profile} onSaved={saved} />
    case 3:
      return <SkillsManager professionId={profile.main_profession?.id} />
    case 4:
      return <BackgroundManager />
    case 5:
      return <LanguagesManager />
    case 6:
      return <LocationStep profile={profile} onSaved={saved} />
    case 7:
      return <AvailabilityStep profile={profile} onSaved={saved} />
    default:
      return <PreviewStep profile={profile} />
  }
}

function Editor({ profile }: { profile: ProfessionalProfile }) {
  const [params, setParams] = useSearchParams()
  const requested = Number(params.get('etape') ?? '1')
  const step = Number.isInteger(requested) && requested >= 1 && requested <= STEPS.length ? requested : 1
  const goTo = (target: number) => {
    setParams({ etape: String(target) })
    window.scrollTo?.(0, 0)
  }
  const current = STEPS[step - 1]

  return (
    <Container className="max-w-4xl space-y-6 py-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-sm font-medium text-accent-700">Mon profil professionnel</p>
          <h1 className="text-2xl font-bold text-primary-900">
            Étape {step} sur {STEPS.length} : {current.title}
          </h1>
        </div>
        <ButtonLink to={paths.professionalSpace} variant="ghost">
          Retour à mon espace
        </ButtonLink>
      </div>
      <ProgressBar value={profile.completion.percentage} label="Complétion du profil" />

      <nav aria-label="Étapes du profil" className="-mx-4 overflow-x-auto px-4">
        <ol className="flex min-w-max gap-2">
          {STEPS.map((item, index) => (
            <li key={item.title}>
              <button
                type="button"
                onClick={() => goTo(index + 1)}
                aria-current={index + 1 === step ? 'step' : undefined}
                className={cn(
                  'min-h-10 rounded-full border px-3 text-sm font-medium',
                  index + 1 === step ? 'border-primary-700 bg-primary-700 text-white' : 'border-line bg-white hover:bg-sand-100',
                )}
              >
                {index + 1}. {item.title}
              </button>
            </li>
          ))}
        </ol>
      </nav>

      {profile.visibility_status === 'SUSPENDED' && (
        <FormAlert tone="error">Votre profil est suspendu : vos modifications sont enregistrées mais il n’est pas visible.</FormAlert>
      )}

      <Card className="space-y-5">
        <p className="text-muted">{current.intro}</p>
        <StepContent step={step} profile={profile} next={() => goTo(Math.min(step + 1, STEPS.length))} />
      </Card>

      <div className="flex justify-between gap-2">
        <Button variant="ghost" disabled={step === 1} onClick={() => goTo(step - 1)}>
          <ArrowLeft aria-hidden="true" className="size-4" />
          Étape précédente
        </Button>
        {step < STEPS.length && (
          <Button variant="secondary" onClick={() => goTo(step + 1)}>
            Étape suivante
            <ArrowRight aria-hidden="true" className="size-4" />
          </Button>
        )}
      </div>
    </Container>
  )
}

export function ProfileEditorPage() {
  return <ProfessionalGate>{(profile) => <Editor profile={profile} />}</ProfessionalGate>
}
