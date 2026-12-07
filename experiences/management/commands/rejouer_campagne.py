"""Rejoue la campagne : remet toutes les exécutions en attente, les relance,
et vérifie que les mesures sont IDENTIQUES (reproductibilité grâce aux graines).

    python manage.py rejouer_campagne
"""
from django.core.management.base import BaseCommand, CommandError

from experiences import services
from experiences.models import Execution


class Command(BaseCommand):
    help = "Rejoue la campagne et compare les mesures"

    def handle(self, *args, **options):
        avant = {e.pk: (e.hits1, e.hits10, e.mrr)
                 for e in Execution.objects.filter(statut="terminee")}
        if not avant:
            raise CommandError("Aucune exécution terminée à rejouer.")
        Execution.objects.filter(pk__in=avant).update(statut="attente")
        services.executer_en_attente(len(avant) + 10)
        diff = [pk for pk, m in avant.items()
                if (lambda e: (e.hits1, e.hits10, e.mrr))(Execution.objects.get(pk=pk)) != m]
        if diff:
            raise CommandError(f"{len(diff)} exécution(s) donnent des mesures différentes.")
        self.stdout.write(self.style.SUCCESS(
            f"{len(avant)} exécutions rejouées : mesures identiques (reproductible)."))
