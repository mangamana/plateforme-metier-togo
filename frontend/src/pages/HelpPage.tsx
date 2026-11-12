import { ButtonLink } from '../components/ui/Button'
import { Container } from '../components/ui/Container'
import { paths } from '../routes/paths'

const STEPS = [
  { title: 'Créez votre compte', text: 'Touchez « Créer mon compte ». Écrivez votre prénom, votre nom, votre numéro de téléphone et un mot de passe. Vous recevrez un code par SMS pour confirmer votre numéro.' },
  { title: 'Choisissez ce que vous voulez faire', text: 'Sur la page d’accueil, touchez une grande case : trouver un artisan, chercher du travail, apprendre un métier ou acheter et vendre du matériel.' },
  { title: 'Contactez la personne', text: 'Ouvrez l’annonce ou le profil, puis touchez le bouton pour contacter la personne (par exemple « Contacter le propriétaire »). Vous pouvez écrire, envoyer une photo ou enregistrer votre voix.' },
  { title: 'Suivez tout dans « Mon espace »', text: 'Vos demandes, vos candidatures et vos messages sont rangés au même endroit. Une pastille orange vous montre ce qui est nouveau.' },
]

const QUESTIONS = [
  { q: 'Je n’arrive pas à lire : comment agrandir le texte ?', a: 'Touchez le bouton « Aa » en haut de l’écran. Chaque touche rend le texte plus grand : normal, grand, très grand.' },
  { q: 'Je n’ai pas reçu le code SMS.', a: 'Attendez une minute, puis touchez « Renvoyer le code ». Vérifiez que votre numéro est bien écrit, sans espace en trop.' },
  { q: 'J’ai oublié mon mot de passe.', a: 'Sur la page « Se connecter », touchez « Mot de passe oublié ». Vous recevrez un code par SMS pour en choisir un nouveau.' },
  { q: 'Est-ce que je dois payer ?', a: 'Chercher un artisan, un travail ou une formation ne coûte rien. Aucun paiement n’est demandé sur cette plateforme sans que cela soit clairement indiqué.' },
  { q: 'Quelqu’un me demande de l’argent ou mon code secret.', a: 'Ne donnez jamais votre mot de passe ni un code reçu par SMS. Touchez « Signaler » sur l’annonce ou le profil pour prévenir l’équipe.' },
]

/** Aide en mots simples : les étapes de base et les questions les plus fréquentes. */
export function HelpPage() {
  return (
    <Container className="max-w-3xl space-y-8 py-8">
      <div>
        <h1 className="text-3xl font-bold text-primary-900">Comment ça marche ?</h1>
        <p className="mt-2 text-xl text-ink">Quatre étapes simples pour bien commencer.</p>
      </div>

      <ol className="space-y-4">
        {STEPS.map((step, index) => (
          <li key={step.title} className="flex gap-4 rounded-3xl border-2 border-line bg-white p-5">
            <span aria-hidden="true" className="flex size-12 shrink-0 items-center justify-center rounded-full bg-primary-700 text-2xl font-bold text-white">
              {index + 1}
            </span>
            <div>
              <h2 className="text-xl font-bold text-primary-900">{step.title}</h2>
              <p className="mt-1 text-lg text-ink">{step.text}</p>
            </div>
          </li>
        ))}
      </ol>

      <section aria-labelledby="faq-title" className="space-y-3">
        <h2 id="faq-title" className="text-2xl font-bold text-primary-900">Questions fréquentes</h2>
        {QUESTIONS.map((item) => (
          <details key={item.q} className="rounded-2xl border-2 border-line bg-white p-4">
            <summary className="min-h-12 cursor-pointer text-lg font-semibold text-primary-900">{item.q}</summary>
            <p className="mt-2 text-lg text-ink">{item.a}</p>
          </details>
        ))}
      </section>

      <div className="flex flex-wrap gap-3">
        <ButtonLink to={paths.register} size="lg">Créer mon compte</ButtonLink>
        <ButtonLink to={paths.home} variant="secondary" size="lg">Retour à l’accueil</ButtonLink>
      </div>
    </Container>
  )
}
