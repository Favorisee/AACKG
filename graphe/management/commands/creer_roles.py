"""Crée les groupes lecteur / analyste / chercheur (séance 9). Rejouable sans doublon.

    python manage.py creer_roles            # les trois groupes
    python manage.py creer_roles --demo     # + trois comptes de test
"""
from django.contrib.auth.models import Group, Permission, User
from django.core.management.base import BaseCommand

ROLES = {
    "lecteur": ["graphe.view_entite", "graphe.view_fait",
                "graphe.view_regle", "experiences.view_experience",
                "experiences.view_execution"],
    "analyste": ["experiences.exporter_resultats"],
    "chercheur": ["graphe.add_regle", "graphe.change_regle",
                  "graphe.delete_regle",
                  "experiences.add_experience", "experiences.add_execution"],
}
# chaque rôle reprend les droits du précédent (moindre privilège, mais cumulatif)
HERITAGE = {"analyste": ["lecteur"], "chercheur": ["lecteur", "analyste"]}

COMPTES_DEMO = {   # identifiant -> (groupe, mot de passe de DÉMONSTRATION)
    "lecteur1": ("lecteur", "Lecteur-2026-demo"),
    "analyste1": ("analyste", "Analyste-2026-demo"),
    "chercheur1": ("chercheur", "Chercheur-2026-demo"),
}


class Command(BaseCommand):
    help = "Crée les groupes lecteur, analyste, chercheur"

    def add_arguments(self, parser):
        parser.add_argument("--demo", action="store_true",
                            help="crée aussi trois comptes de test")

    def handle(self, *args, **options):
        for nom in ROLES:
            groupe, _ = Group.objects.get_or_create(name=nom)
            codes = ROLES[nom] + [c for p in HERITAGE.get(nom, []) for c in ROLES[p]]
            groupe.permissions.set([
                Permission.objects.get(content_type__app_label=c.split(".")[0],
                                       codename=c.split(".")[1]) for c in codes])
            self.stdout.write(f"{nom} : {groupe.permissions.count()} permissions")
        if options["demo"]:
            for login, (nom_groupe, mdp) in COMPTES_DEMO.items():
                u, cree = User.objects.get_or_create(username=login)
                if cree:
                    u.set_password(mdp)    # haché (PBKDF2), jamais stocké en clair
                    u.save()
                u.groups.set([Group.objects.get(name=nom_groupe)])
                self.stdout.write(f"compte {login} ({nom_groupe})")
