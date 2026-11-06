"""
Tâches planifiées de la phase 4 (à exécuter une à plusieurs fois par jour) :

    python manage.py run_scheduled_tasks

- expire les demandes publiées dont la date limite est dépassée (et leurs propositions en attente) ;
- expire les propositions dont la date de validité est dépassée ;
- envoie les rappels (demande bientôt expirée, prestation terminée non évaluée, formation qui commence),
  une seule fois chacun.

Idempotent : relancer la commande ne duplique rien. Sous Windows, la planifier avec le Planificateur de
tâches ; l'ajout de Celery beat (phase ultérieure) remplacera ce mécanisme sans changer le code métier.
"""

from django.core.management.base import BaseCommand

from apps.billing.services import expire_overdue as expire_subscriptions
from apps.jobs.services import expire_overdue as expire_opportunities
from apps.quotes.services import expire_proposals
from apps.services import services
from apps.training.services import send_start_reminders


class Command(BaseCommand):
    help = "Expire les demandes et propositions échues, envoie les rappels."

    def handle(self, *args, **options):
        expired_requests = services.expire_overdue()
        expired_proposals = expire_proposals()
        reminders = services.send_reminders()
        training_reminders = send_start_reminders()
        expired_offers = expire_opportunities()
        subscriptions = expire_subscriptions()
        self.stdout.write(
            self.style.SUCCESS(
                f"{expired_requests} demande(s) expirée(s), {expired_proposals} proposition(s) expirée(s), "
                f"{reminders['expiring']} rappel(s) d'expiration, {reminders['unreviewed']} rappel(s) d'évaluation, "
                f"{training_reminders} rappel(s) de début de formation, {expired_offers} offre(s) expirée(s), "
                f"{subscriptions['expired']} abonnement(s) expiré(s), {subscriptions['reminded']} rappel(s) d'échéance."
            )
        )
