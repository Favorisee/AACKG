"""Crée le plan d'expérience (4 stratégies x 3 taux x 10 graines = 120) et met
les exécutions en attente (séance 7).

    python manage.py creer_campagne --graphe v1.0
"""
from django.core.management.base import BaseCommand, CommandError

from experiences import services
from graphe.models import VersionGraphe


class Command(BaseCommand):
    help = "Crée les expériences de la campagne et les met en attente"

    def add_arguments(self, parser):
        parser.add_argument("--graphe", required=True)
        parser.add_argument("--relation", default="situee_dans")
        parser.add_argument("--taux", type=int, nargs="+", default=[25, 50, 75])
        parser.add_argument("--graines", type=int, default=10)

    def handle(self, graphe, relation, taux, graines, **options):
        try:
            v = VersionGraphe.objects.get(code=graphe)
            n = services.creer_campagne(v, relation, taux, graines)
        except (VersionGraphe.DoesNotExist, ValueError) as e:
            raise CommandError(str(e) if str(e) else "Version inconnue.")
        self.stdout.write(self.style.SUCCESS(
            f"{n} expériences créées et mises en attente"))
