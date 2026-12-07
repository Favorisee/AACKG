"""Installe TOUT d'un coup sur une base vide (pratique pour la reconstruction) :

    python manage.py migrate
    python manage.py installer_demo

Enchaîne : import v1.0 (gelée) -> règle -> rôles + comptes de test ->
campagne de 120 expériences -> exécution des 120.
"""
from django.core.management import call_command
from django.core.management.base import BaseCommand

from graphe.models import VersionGraphe


class Command(BaseCommand):
    help = "Importe v1.0, crée règles, rôles, campagne et exécute les 120 expériences"

    def handle(self, *args, **options):
        if not VersionGraphe.objects.filter(code="v1.0").exists():
            call_command("importer_graphe", "donnees/graphe_v1.csv",
                         graphe="v1.0", geler=True, stdout=self.stdout)
        call_command("creer_regles", stdout=self.stdout)
        call_command("creer_roles", demo=True, stdout=self.stdout)
        call_command("creer_campagne", graphe="v1.0", stdout=self.stdout)
        call_command("executer_experiences", max=200, stdout=self.stdout)
