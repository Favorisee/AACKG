"""Tests automatiques de l'application graphe (séance 9).
Lancer :  python manage.py test
"""
import csv
import tempfile
from pathlib import Path

from django.contrib.auth.models import Group, User
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from . import stats
from .forms import RegleForm
from .models import Entite, Fait, Regle, Relation, TypeEntite, VersionGraphe
from .services import (donnees_graphe, empreinte, exporter_turtle, valider,
                       version_courante)


class BaseGraphe(TestCase):
    """Petit graphe : Bafoussam et Dschang (villes), Ouest (région)."""

    @classmethod
    def setUpTestData(cls):
        cls.ville = TypeEntite.objects.create(code="ville", libelle="Ville")
        cls.region = TypeEntite.objects.create(code="region", libelle="Région")
        cls.bafoussam = Entite.objects.create(nom="Bafoussam", type=cls.ville)
        cls.dschang = Entite.objects.create(nom="Dschang", type=cls.ville)
        cls.ouest = Entite.objects.create(nom="Ouest", type=cls.region)
        cls.rel = Relation.objects.create(code="situee_dans", libelle="située dans")
        cls.v = VersionGraphe.objects.create(code="test")
        Fait.objects.create(version=cls.v, sujet=cls.bafoussam,
                            relation=cls.rel, objet=cls.ouest, source="test")


class ModelesTests(BaseGraphe):
    def test_version_gelee_non_modifiable(self):
        self.v.gelee = True
        self.v.save()
        with self.assertRaises(ValidationError):
            Fait.objects.create(version=self.v, sujet=self.dschang,
                                relation=self.rel, objet=self.ouest)

    def test_fait_sans_boucle(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Fait.objects.create(version=self.v, sujet=self.ouest,
                                relation=self.rel, objet=self.ouest)

    def test_objet_ou_valeur_jamais_les_deux(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Fait.objects.create(version=self.v, sujet=self.dschang, relation=self.rel,
                                objet=self.ouest, valeur="x")

    def test_doublon_refuse(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Fait.objects.create(version=self.v, sujet=self.bafoussam,
                                relation=self.rel, objet=self.ouest)

    def test_empreinte_stable(self):
        self.assertEqual(empreinte(self.v), empreinte(self.v))
        self.assertEqual(len(empreinte(self.v)), 64)

    def test_str(self):
        self.assertEqual(str(Fait.objects.first()), "Bafoussam située dans Ouest")


class ValidationTests(BaseGraphe):
    def test_validation_detecte_mauvais_type_et_cardinalite(self):
        Regle.objects.create(relation=self.rel, type_sujet=self.ville,
                             type_objet=self.region, max_objets=1)
        Fait.objects.create(version=self.v, sujet=self.bafoussam,
                            relation=self.rel, objet=self.dschang)
        motifs = [m for _, m in valider(self.v)]
        self.assertTrue(any("objet devrait" in m for m in motifs))
        self.assertTrue(any("maximum 1" in m for m in motifs))

    def test_aucune_violation_si_graphe_correct(self):
        Regle.objects.create(relation=self.rel, type_sujet=self.ville,
                             type_objet=self.region, max_objets=1)
        self.assertEqual(valider(self.v), [])

    def test_formulaire_refuse_regle_incoherente_avec_faits_geles(self):
        self.v.gelee = True
        self.v.save()
        f = RegleForm({"relation": self.rel.pk, "type_sujet": self.region.pk,
                       "type_objet": self.ville.pk, "active": True})
        self.assertFalse(f.is_valid())
        self.assertIn("violeraient", str(f.errors))


class ImportTests(TestCase):
    def test_import_csv_et_commande_idempotente(self):
        with tempfile.TemporaryDirectory() as d:
            chemin = Path(d) / "mini.csv"
            with open(chemin, "w", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                w.writerow(["sujet", "type_sujet", "relation", "objet", "type_objet", "source", "fictif"])
                w.writerow(["Ouest", "region", "region_de", "Cameroun", "pays", "src", 0])
                w.writerow(["Dschang", "ville", "situee_dans", "Ouest", "region", "src", 0])
                w.writerow(["Marché de Dschang", "marche", "se_tient_a", "Dschang", "ville", "src", 1])
            call_command("importer_graphe", str(chemin), graphe="vt", geler=True, stdout=open("/dev/null", "w"))
            v = VersionGraphe.objects.get(code="vt")
            self.assertEqual(v.faits.count(), 3)
            self.assertTrue(v.gelee)
            self.assertEqual(Entite.objects.filter(fictive=True).count(), 1)
            from django.core.management.base import CommandError
            with self.assertRaises(CommandError):
                call_command("importer_graphe", str(chemin), graphe="vt")


class VuesTests(BaseGraphe):
    def test_accueil_public(self):
        r = self.client.get(reverse("graphe:accueil"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Statistiques de la base")

    def test_accueil_choix_statistique(self):
        r = self.client.get(reverse("graphe:accueil"), {"stat": "types"})
        self.assertContains(r, "Entités par type")

    def test_entite_inconnue_404(self):
        r = self.client.get(reverse("graphe:entite", args=[9999]))
        self.assertEqual(r.status_code, 404)

    def test_recherche_filtre_par_type(self):
        r = self.client.get(reverse("graphe:entites"), {"q": "baf", "type": "ville"})
        self.assertContains(r, "Bafoussam")
        self.assertNotContains(r, "Dschang")

    def test_fiche_sans_requetes_n_plus_1(self):
        with self.assertNumQueries(3):
            self.client.get(reverse("graphe:entite", args=[self.bafoussam.pk]))

    def test_xss_echappe(self):
        e = Entite.objects.create(nom="<script>alert(1)</script>", type=self.ville)
        r = self.client.get(reverse("graphe:entite", args=[e.pk]))
        self.assertNotContains(r, "<script>alert(1)</script>")
        self.assertContains(r, "&lt;script&gt;")

    def test_export_turtle_et_api(self):
        r = self.client.get(reverse("graphe:export_turtle"), {"v": "test"})
        self.assertContains(r, "voc:situee_dans")
        r = self.client.get(reverse("graphe:api_graphe"), {"v": "test"})
        self.assertEqual(len(r.json()["noeuds"]), 2)


class DroitsTests(BaseGraphe):
    def _compte(self, nom, groupe=None):
        u = User.objects.create_user(nom, password="motdepasse-2026")
        if groupe:
            call_command("creer_roles", stdout=open("/dev/null", "w"))
            u.groups.add(Group.objects.get(name=groupe))
        return u

    def test_regles_exige_connexion(self):
        r = self.client.get(reverse("graphe:regles"))
        self.assertEqual(r.status_code, 302)

    def test_creer_regle_exige_permission(self):
        url = reverse("graphe:regle_creer")
        self.assertEqual(self.client.get(url).status_code, 302)       # anonyme
        self.client.force_login(self._compte("lecteur", "lecteur"))
        self.assertEqual(self.client.get(url).status_code, 403)       # sans droit

    def test_chercheur_peut_creer_une_regle(self):
        self.client.force_login(self._compte("chercheur", "chercheur"))
        r = self.client.post(reverse("graphe:regle_creer"), {
            "relation": self.rel.pk, "type_sujet": self.ville.pk,
            "type_objet": self.region.pk, "max_objets": 1, "active": "on"})
        self.assertRedirects(r, reverse("graphe:regles"))
        self.assertEqual(Regle.objects.count(), 1)

    def test_roles_creent_le_bon_nombre_de_permissions(self):
        call_command("creer_roles", stdout=open("/dev/null", "w"))
        self.assertEqual(Group.objects.get(name="lecteur").permissions.count(), 5)
        self.assertEqual(Group.objects.get(name="analyste").permissions.count(), 6)
        self.assertEqual(Group.objects.get(name="chercheur").permissions.count(), 11)


class StatsTests(BaseGraphe):
    def test_tableau_de_frequences(self):
        t = stats.tableau_frequences([("a", 3), ("b", 1)])
        self.assertEqual(t["total"], 4)
        self.assertAlmostEqual(t["lignes"][0]["pct"], 75.0)
        self.assertAlmostEqual(t["lignes"][1]["cumul"], 100.0)

    def test_toutes_les_statistiques_s_executent(self):
        for code in stats.STATS:
            self.assertIn("lignes", stats.calculer(code, self.v))

    def test_version_courante_et_donnees_graphe(self):
        self.assertEqual(version_courante(), self.v)
        self.assertEqual(len(donnees_graphe(self.v)["aretes"]), 1)
        self.assertIn("aackg:bafoussam", exporter_turtle(self.v))


class StatsCroiseesEtGraphiquesTests(BaseGraphe):
    """Statistiques croisées (cluster), fragment, API JSON, CSV."""

    def test_toutes_les_statistiques_calculent(self):
        for code in stats.STATS:
            r = stats.calculer(code, self.v)
            self.assertIn(r["kind"], ("simple", "croise"))
            self.assertEqual(len(r["chart"]["categories"]), len(r["lignes"]))

    def test_croisee_totaux_coherents(self):
        r = stats.calculer("types_nature", self.v)
        self.assertEqual(r["kind"], "croise")
        self.assertEqual(r["total"], sum(r["totaux_series"]))
        self.assertEqual(r["total"], Entite.objects.count())
        for l in r["lignes"]:
            self.assertEqual(l["total"], sum(l["valeurs"]))

    def test_fragment_html(self):
        rep = self.client.get(reverse("graphe:stat_fragment"), {"stat": "types_nature", "v": "test"})
        self.assertEqual(rep.status_code, 200)
        self.assertContains(rep, "donnees-stat")
        self.assertContains(rep, "Barres groupées")

    def test_api_stat_json_et_404(self):
        rep = self.client.get(reverse("graphe:api_stat", args=["relations"]), {"v": "test"})
        self.assertEqual(rep.json()["total"], 1)
        self.assertEqual(self.client.get(reverse("graphe:api_stat", args=["nimporte"])).status_code, 404)

    def test_export_csv(self):
        rep = self.client.get(reverse("graphe:export_stat_csv", args=["relations"]), {"v": "test"})
        self.assertIn("attachment", rep["Content-Disposition"])
        self.assertIn("situee_dans;1", rep.content.decode("utf-8-sig"))

    def test_accueil_a_les_boutons_export(self):
        rep = self.client.get(reverse("graphe:accueil"))
        for ident in ("export-png", "export-svg", "graphe-png", "charts.js"):
            self.assertContains(rep, ident)


class NouvellesPagesTests(BaseGraphe):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        call_command("creer_roles")
        cls.chercheur = User.objects.create_user("c", password="Motdepasse-2026")
        cls.chercheur.groups.add(Group.objects.get(name="chercheur"))
        cls.lecteur = User.objects.create_user("l", password="Motdepasse-2026")
        cls.lecteur.groups.add(Group.objects.get(name="lecteur"))
        cls.regle = Regle.objects.create(relation=cls.rel, type_sujet=cls.ville,
                                         type_objet=cls.region, max_objets=1)

    def test_pages_publiques(self):
        for nom in ("projet", "faits", "versions", "http", "export_shacl"):
            self.assertEqual(self.client.get(reverse(f"graphe:{nom}")).status_code, 200, nom)
        self.assertEqual(self.client.get(reverse("graphe:version", args=["test"])).status_code, 200)
        self.assertEqual(self.client.get(reverse("graphe:version", args=["zzz"])).status_code, 404)

    def test_faits_filtre(self):
        rep = self.client.get(reverse("graphe:faits"), {"v": "test", "q": "Bafou"})
        self.assertContains(rep, "Bafoussam")
        rep = self.client.get(reverse("graphe:faits"), {"v": "test", "q": "xyz"})
        self.assertNotContains(rep, "Bafoussam<")

    def test_http_demo_post_csrf(self):
        from django.test import Client
        c = Client(enforce_csrf_checks=True)
        self.assertEqual(c.post(reverse("graphe:http"), {"message": "a"}).status_code, 403)
        rep = self.client.post(reverse("graphe:http"), {"message": "bonjour"})
        self.assertContains(rep, "bonjour")

    def test_codes_http(self):
        codes = {200: 200, 301: 301, 302: 302, 403: 403, 404: 404}
        for c, attendu in codes.items():
            self.assertEqual(self.client.get(reverse("graphe:http_code", args=[c])).status_code, attendu)

    def test_shacl(self):
        txt = self.client.get(reverse("graphe:export_shacl")).content.decode()
        self.assertIn("sh:maxCount 1", txt)
        self.assertIn("sh:targetClass voc:ville", txt)

    def test_regle_modifier_supprimer_droits(self):
        url_m = reverse("graphe:regle_modifier", args=[self.regle.pk])
        url_s = reverse("graphe:regle_supprimer", args=[self.regle.pk])
        self.assertEqual(self.client.get(url_m).status_code, 302)          # anonyme
        self.client.force_login(self.lecteur)
        self.assertEqual(self.client.get(url_m).status_code, 403)          # sans droit
        self.assertEqual(self.client.post(url_s).status_code, 403)
        self.client.force_login(self.chercheur)
        self.assertEqual(self.client.get(url_m).status_code, 200)
        self.assertEqual(self.client.get(url_s).status_code, 200)          # confirmation
        self.assertTrue(Regle.objects.filter(pk=self.regle.pk).exists())   # GET ne supprime pas
        self.client.post(url_s)
        self.assertFalse(Regle.objects.filter(pk=self.regle.pk).exists())

    def test_regle_modifier_enregistre(self):
        self.client.force_login(self.chercheur)
        self.client.post(reverse("graphe:regle_modifier", args=[self.regle.pk]),
                         {"relation": self.rel.pk, "type_sujet": self.ville.pk,
                          "type_objet": self.region.pk, "max_objets": 2, "active": "on"})
        self.regle.refresh_from_db()
        self.assertEqual(self.regle.max_objets, 2)

    def test_changement_mot_de_passe(self):
        self.assertEqual(self.client.get(reverse("password_change")).status_code, 302)
        self.client.force_login(self.lecteur)
        self.assertEqual(self.client.get(reverse("password_change")).status_code, 200)
