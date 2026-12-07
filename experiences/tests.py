"""Tests du moteur, des services et des résultats (séances 7 à 9)."""
from django.contrib.auth.models import Group, User
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from graphe.models import Entite, Fait, Regle, Relation, TypeEntite, VersionGraphe

from . import moteur, services
from .analyse import bootstrap, holm, permutation
from .models import Execution

# petit graphe fixe : 6 villes (V), 2 régions (R) et la relation "s" (située dans)
TYPES = {f"v{i}": "ville" for i in range(6)} | {"r1": "region", "r2": "region", "p": "produit"}
FAITS = {("v0", "s", "r1"), ("v1", "s", "r1"), ("v2", "s", "r1"),
         ("v3", "s", "r2"), ("v4", "s", "r2"), ("v5", "s", "r2"),
         ("v0", "v", "v1"), ("v1", "v", "v2"), ("v3", "v", "v4"), ("v4", "v", "v5"),
         ("v2", "v", "v3"), ("p", "a", "v0"), ("p", "a", "v1")}


class MoteurTests(SimpleTestCase):
    def test_masquer_reproductible_et_depend_de_la_graine(self):
        cibles = [f for f in FAITS if f[1] == "s"]
        self.assertEqual(masquer(cibles, 50, 7), masquer(cibles, 50, 7))
        self.assertEqual(len(masquer(cibles, 50, 7)), 3)
        self.assertNotEqual(masquer(cibles, 50, 7), masquer(cibles, 50, 8))

    def test_execution_reproductible(self):
        a = moteur.executer(FAITS, TYPES, "s", "region", "filtrage", 50, 3)
        b = moteur.executer(FAITS, TYPES, "s", "region", "filtrage", 50, 3)
        for c in ["hits1", "hits10", "mrr"]:
            self.assertEqual(a[c], b[c])

    def test_filtrage_ne_garde_que_le_bon_type(self):
        liste, retires = moteur.appliquer(
            "filtrage", [("v1", 2.0), ("r1", 1.0)], lambda e: TYPES[e] != "region", None)
        self.assertEqual(liste, ["r1"])
        self.assertEqual(retires, 1)

    def test_annotation_ne_retire_rien_mais_reordonne(self):
        liste, retires = moteur.appliquer(
            "annotation", [("v1", 2.0), ("r1", 1.5)], lambda e: TYPES[e] != "region", None)
        self.assertEqual(liste, ["r1", "v1"])      # 2.0*0.5 = 1.0 < 1.5
        self.assertEqual(retires, 0)

    def test_strategie_inconnue(self):
        with self.assertRaises(ValueError):
            moteur.appliquer("magie", [("a", 1)], lambda e: False, None)

    def test_budget_depasse(self):
        with self.assertRaises(moteur.BudgetDepasse):
            moteur.executer(FAITS, TYPES, "s", "region", "aucune", 50, 1, budget_s=-1)

    def test_holm_exemple_du_cours(self):
        p = holm({"a": .01, "b": .04, "c": .03})
        self.assertAlmostEqual(p["a"], 0.03)
        self.assertAlmostEqual(p["c"], 0.06)
        self.assertAlmostEqual(p["b"], 0.06)

    def test_bootstrap_et_permutation_reproductibles(self):
        d = [0.1, 0.2, 0.15, 0.05, 0.12]
        self.assertEqual(bootstrap(d), bootstrap(d))
        self.assertEqual(permutation(d), permutation(d))
        lo, hi = bootstrap(d)
        self.assertLessEqual(lo, hi)


masquer = moteur.masquer


class CampagneTests(TestCase):
    """Campagne complète sur le vrai fichier de données (rejouable, reproductible)."""

    @classmethod
    def setUpTestData(cls):
        call_command("importer_graphe", "donnees/graphe_v1.csv", graphe="v1.0",
                     geler=True, stdout=open("/dev/null", "w"))
        call_command("creer_regles", stdout=open("/dev/null", "w"))

    def test_empreinte_du_cours(self):
        self.assertEqual(VersionGraphe.objects.get(code="v1.0").empreinte[:12], "def5c646e62f")
        self.assertEqual(Fait.objects.filter(version__code="v1.0").count(), 422)
        self.assertEqual(Entite.objects.count(), 160)

    def test_version_de_reference_sans_violation(self):
        from graphe.services import valider
        self.assertEqual(valider(VersionGraphe.objects.get(code="v1.0")), [])
        self.assertEqual(len(valider(VersionGraphe.objects.get(code="v0.2-test"))), 3)

    def test_campagne_de_120_et_reproductibilite(self):
        v = VersionGraphe.objects.get(code="v1.0")
        self.assertEqual(services.creer_campagne(v), 120)
        self.assertEqual(services.creer_campagne(v), 0)        # rejouable
        self.assertEqual(len(services.executer_en_attente(200)), 120)
        mesures = {e.experience.code: e.hits10 for e in Execution.objects.select_related("experience")}
        self.assertTrue(all(e.statut == "terminee" and e.empreinte_graphe[:12] == "def5c646e62f"
                            for e in Execution.objects.all()))
        # on supprime les exécutions, on relance : mêmes mesures
        Execution.objects.update(statut="attente", hits10=None)
        services.executer_en_attente(200)
        for e in Execution.objects.select_related("experience"):
            self.assertEqual(e.hits10, mesures[e.experience.code])

    def test_version_non_gelee_refusee(self):
        v = VersionGraphe.objects.get(code="v0.2-test")
        with self.assertRaises(ValueError):
            services.creer_campagne(v)


class ResultatsDroitsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("installer_demo", stdout=open("/dev/null", "w"))

    def test_tableau_exige_connexion(self):
        self.assertEqual(self.client.get(reverse("experiences:tableau")).status_code, 302)

    def test_lecteur_voit_le_tableau_mais_ne_peut_pas_exporter(self):
        self.client.force_login(User.objects.get(username="lecteur1"))
        self.assertEqual(self.client.get(reverse("experiences:tableau")).status_code, 200)
        self.assertEqual(self.client.get(reverse("experiences:export_csv")).status_code, 403)

    def test_analyste_exporte_en_csv(self):
        self.client.force_login(User.objects.get(username="analyste1"))
        r = self.client.get(reverse("experiences:export_csv"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "text/csv; charset=utf-8")
        self.assertEqual(len(r.content.decode().strip().splitlines()), 121)

    def test_lancer_campagne_refuse_en_get_et_sans_droit(self):
        url = reverse("experiences:campagne_lancer")
        self.client.force_login(User.objects.get(username="analyste1"))
        self.assertEqual(self.client.post(url).status_code, 403)
        self.client.force_login(User.objects.get(username="chercheur1"))
        self.assertEqual(self.client.get(url).status_code, 405)       # GET interdit
        self.assertEqual(self.client.post(url).status_code, 302)

    def test_conclusions_et_json(self):
        self.client.force_login(User.objects.get(username="lecteur1"))
        r = self.client.get(reverse("experiences:conclusions"))
        self.assertContains(r, "H1.")
        self.assertContains(r, "placebo")
        r = self.client.get(reverse("experiences:api_resume"))
        self.assertEqual(len(r.json()["resultats"]), 12)


class NouvellesPagesExperiencesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        from django.contrib.auth.models import Group, User
        from django.core.management import call_command
        call_command("creer_roles")
        v = VersionGraphe.objects.create(code="t", gelee=True)
        ville = TypeEntite.objects.create(code="ville", libelle="Ville")
        region = TypeEntite.objects.create(code="region", libelle="Région")
        cls.rel = Relation.objects.create(code="situee_dans", libelle="située dans")
        Regle.objects.create(relation=cls.rel, type_sujet=ville, type_objet=region, max_objets=1)
        cls.v = v
        cls.chercheur = User.objects.create_user("c", password="Motdepasse-2026")
        cls.chercheur.groups.add(Group.objects.get(name="chercheur"))
        cls.lecteur = User.objects.create_user("l", password="Motdepasse-2026")
        cls.lecteur.groups.add(Group.objects.get(name="lecteur"))

    def donnees(self, graine=1):
        return {"relation_cible": self.rel.pk, "strategie": "filtrage", "taux_rarete": 25,
                "graine": graine, "nb_candidats": 10, "budget_secondes": 60}

    def test_creation_droits(self):
        url = reverse("experiences:creer")
        self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(self.lecteur)
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_creation_et_doublon(self):
        self.client.force_login(self.chercheur)
        rep = self.client.post(reverse("experiences:creer"), self.donnees())
        self.assertEqual(rep.status_code, 302)
        self.assertEqual(Execution.objects.count(), 1)
        rep = self.client.post(reverse("experiences:creer"), self.donnees())   # même cellule
        self.assertEqual(rep.status_code, 200)
        self.assertEqual(Execution.objects.count(), 1)

    def test_detail_et_lancer_post_seulement(self):
        self.client.force_login(self.chercheur)
        self.client.post(reverse("experiences:creer"), self.donnees())
        ex = Execution.objects.get()
        self.assertEqual(self.client.get(reverse("experiences:detail", args=[ex.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("experiences:lancer", args=[ex.pk])).status_code, 405)

    def test_liste_filtree(self):
        self.client.force_login(self.chercheur)
        self.client.post(reverse("experiences:creer"), self.donnees())
        rep = self.client.get(reverse("experiences:liste"), {"strategie": "placebo"})
        self.assertContains(rep, "Aucune exécution.")
        rep = self.client.get(reverse("experiences:liste"), {"strategie": "filtrage"})
        self.assertContains(rep, "experiences/executions/")
