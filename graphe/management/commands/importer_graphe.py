"""Importe un CSV de faits dans une NOUVELLE version du graphe (séance 4).

    python manage.py importer_graphe donnees/graphe_v1.csv --graphe v1.0 --geler
"""
import csv

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from graphe.models import Entite, Fait, Relation, TypeEntite, VersionGraphe
from graphe.services import empreinte  # noqa: F401  (réexportée : le cours la place ici)


class Command(BaseCommand):
    help = "Importe un CSV de faits dans une nouvelle version"

    def add_arguments(self, parser):
        parser.add_argument("fichier")
        parser.add_argument("--graphe", required=True)          # v1.0
        parser.add_argument("--geler", action="store_true")

    @transaction.atomic   # tout ou rien : une erreur annule l'import entier
    def handle(self, fichier, graphe, geler, **options):
        if VersionGraphe.objects.filter(code=graphe).exists():
            raise CommandError(f"La version {graphe} existe déjà.")
        v = VersionGraphe.objects.create(code=graphe)

        with open(fichier, encoding="utf-8") as f:   # UTF-8 obligatoire (accents)
            lignes = list(csv.DictReader(f))

        types, relations, entites = {}, {}, {}

        def type_(code):
            if code not in types:
                types[code], _ = TypeEntite.objects.get_or_create(
                    code=code, defaults={"libelle": code.capitalize()})
            return types[code]

        def entite(nom, type_code, fictif):
            # get_or_create : l'entité est créée à sa 1re apparition ;
            # `fictive` n'est donc fixée qu'à la création
            if nom not in entites:
                entites[nom], _ = Entite.objects.get_or_create(
                    nom=nom, defaults={"type": type_(type_code),
                                       "fictive": fictif == "1"})
            return entites[nom]

        faits = []
        for l in lignes:
            if l["relation"] not in relations:
                relations[l["relation"]], _ = Relation.objects.get_or_create(
                    code=l["relation"],
                    defaults={"libelle": l["relation"].replace("_", " ")})
            faits.append(Fait(
                version=v, relation=relations[l["relation"]], source=l["source"],
                sujet=entite(l["sujet"], l["type_sujet"], l["fictif"]),
                objet=entite(l["objet"], l["type_objet"], l["fictif"])))
        Fait.objects.bulk_create(faits)   # UNE insertion ; contourne save(), donc avant le gel
        v.empreinte = empreinte(v)
        v.gelee = geler
        v.save()
        self.stdout.write(self.style.SUCCESS(
            f"{len(faits)} faits importés dans {graphe}, "
            f"empreinte {v.empreinte[:12]}"))
