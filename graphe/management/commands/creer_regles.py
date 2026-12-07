"""Crée la règle de référence « située dans » (Ville vers Région, 1 objet max)
et la version de test v0.2-test contenant 3 erreurs (TP 6, séance 6)."""
from django.core.management.base import BaseCommand

from graphe.models import Entite, Fait, Regle, Relation, TypeEntite, VersionGraphe


class Command(BaseCommand):
    help = "Crée la règle située dans et la version de test v0.2-test"

    def handle(self, *args, **options):
        rel = Relation.objects.get(code="situee_dans")
        regle, cree = Regle.objects.get_or_create(
            relation=rel,
            defaults={"type_sujet": TypeEntite.objects.get(code="ville"),
                      "type_objet": TypeEntite.objects.get(code="region"),
                      "max_objets": 1})
        self.stdout.write(f"règle : {regle} ({'créée' if cree else 'existante'})")

        v, cree = VersionGraphe.objects.get_or_create(code="v0.2-test")
        if cree:   # version NON gelée avec exactement trois violations
            e = lambda nom: Entite.objects.get(nom=nom)   # noqa: E731
            for s, o in [("Bafoussam", "Ouest"),       # correct
                         ("Bafoussam", "Dschang"),     # objet : une ville au lieu d'une région
                         ("Cacao", "Centre")]:         # sujet : un produit au lieu d'une ville
                Fait.objects.create(version=v, sujet=e(s), relation=rel, objet=e(o),
                                    source="Version de test (TP 6)")
            self.stdout.write("version v0.2-test créée (3 violations attendues)")
