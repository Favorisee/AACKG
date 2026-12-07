"""Exécute les exécutions en attente (séance 7).

    python manage.py executer_experiences --max 200
"""
from django.core.management.base import BaseCommand

from experiences import services


class Command(BaseCommand):
    help = "Exécute les exécutions en attente"

    def add_arguments(self, parser):
        parser.add_argument("--max", type=int, default=200)

    def handle(self, **options):
        traitees = services.executer_en_attente(options["max"])
        for ex in traitees:
            self.stdout.write(f"{ex.experience.code} {ex.get_statut_display()} "
                              f"en {ex.duree_s or 0:.2f} s")
        self.stdout.write(self.style.SUCCESS(
            f"{len(traitees)} exécution(s) traitée(s)"))
