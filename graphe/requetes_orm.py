"""
FICHE DE REQUÊTES ORM (séances 4 et 8) — à savoir écrire pour mercredi.

Chaque fonction = une question métier + sa requête ORM. La page /orm/ exécute
ces fonctions et affiche leur code source avec leur résultat réel.

Rappels :
  filter() = WHERE          exclude() = WHERE NOT      get() = une seule ligne
  order_by("-x") = ORDER BY x DESC     count() = COUNT(*)
  values()/values_list() = SELECT de colonnes
  a__b__c = jointures (on suit les clés étrangères avec deux soulignés)
  values(...).annotate(Count(...)) = GROUP BY
  Deux conditions DANS LE MÊME filter() portent sur le MÊME fait ;
  dans deux filter() successifs elles peuvent porter sur deux faits différents.
"""
from django.db import connection
from django.db.models import Avg, Count, Q
from django.test.utils import CaptureQueriesContext

from .models import Entite, Fait, VersionGraphe


def _v():
    return VersionGraphe.objects.get(code="v1.0")


def q01_filter_simple():
    """Q1. Quelles entités sont des villes ? (filter + traversée de clé étrangère)"""
    return list(Entite.objects.filter(type__code="ville")
                .values_list("nom", flat=True)[:8])


def q02_exclude():
    """Q2. Combien d'entités ne sont PAS fictives ? (exclude + count)"""
    return Entite.objects.exclude(fictive=True).count()


def q03_get():
    """Q3. Récupérer Bafoussam : get() renvoie UNE ligne (sinon DoesNotExist)"""
    e = Entite.objects.get(nom="Bafoussam")
    return f"{e.nom} ({e.type})"


def q04_villes_de_l_ouest():
    """Q4. Quelles villes sont dans l'Ouest ? (deux conditions, même fait)"""
    return list(Entite.objects.filter(
        faits_sortants__relation__code="situee_dans",
        faits_sortants__objet__nom="Ouest").values_list("nom", flat=True)
        .order_by("nom"))


def q05_regions_cacao():
    """Q5. Quelles régions ont le cacao comme produit principal ?"""
    return list(Fait.objects.filter(
        relation__code="produit_principal", objet__nom="Cacao")
        .values_list("sujet__nom", flat=True).order_by("sujet__nom"))


def q06_marches_cacao():
    """Q6. Combien de marchés vendent du cacao ? (count sur une jointure)"""
    return Entite.objects.filter(
        type__code="marche",
        faits_sortants__relation__code="vend",
        faits_sortants__objet__nom="Cacao").count()


def q07_recherche_icontains():
    """Q7. Recherche « mbou » sans tenir compte de la casse (icontains)"""
    return list(Entite.objects.filter(nom__icontains="mbou")
                .values_list("nom", flat=True))


def q08_in_et_ordre():
    """Q8. Les régions Nord, Sud et Ouest, par ordre alphabétique décroissant (__in, order_by)"""
    return list(Entite.objects.filter(nom__in=["Nord", "Sud", "Ouest"],
                                      type__code="region")
                .order_by("-nom").values_list("nom", flat=True))


def q09_q_objects():
    """Q9. Villes OU régions dont le nom commence par « Ba » (objets Q : | = OR, & = AND, ~ = NOT)"""
    return list(Entite.objects
                .filter(Q(type__code="ville") | Q(type__code="region"),
                        nom__startswith="Ba")
                .values_list("nom", flat=True).order_by("nom"))


def q10_faits_par_relation():
    """Q10. Nombre de faits par relation (values + annotate = GROUP BY)"""
    return list(_v().faits.values("relation__code")
                .annotate(n=Count("id")).order_by("-n")[:5])


def q11_degres():
    """Q11. Les 5 entités de plus fort degré (Count conditionnel + distinct)"""
    v = _v()
    q = (Entite.objects
         .annotate(degre=Count("faits_sortants", filter=Q(faits_sortants__version=v), distinct=True)
                   + Count("faits_entrants", filter=Q(faits_entrants__version=v), distinct=True))
         .order_by("-degre", "nom")[:5])
    return [(e.nom, e.degre) for e in q]


def q12_exists_et_count():
    """Q12. Existe-t-il un marché à Douala ? (exists est plus rapide que len)"""
    return Entite.objects.filter(
        type__code="marche",
        faits_sortants__relation__code="se_tient_a",
        faits_sortants__objet__nom="Douala").exists()


def q13_n_plus_1():
    """Q13. Problème N+1 : requêtes SQL sans puis avec select_related"""
    with CaptureQueriesContext(connection) as sans:
        for f in Fait.objects.filter(relation__code="situee_dans"):
            str(f)                       # accède à sujet, relation, objet : 1 requête chacun
    with CaptureQueriesContext(connection) as avec:
        for f in Fait.objects.filter(relation__code="situee_dans").select_related(
                "sujet", "relation", "objet"):
            str(f)
    return f"sans select_related : {len(sans)} requêtes ; avec : {len(avec)} requête"


def q14_prefetch():
    """Q14. prefetch_related pour un chemin INVERSE (plusieurs objets) : 2 requêtes au total"""
    with CaptureQueriesContext(connection) as c:
        regions = Entite.objects.filter(type__code="region").prefetch_related("faits_entrants")[:3]
        resultat = [(r.nom, len(r.faits_entrants.all())) for r in regions]
    return f"{resultat} en {len(c)} requêtes"


def q15_aggregate():
    """Q15. aggregate() = UNE seule valeur pour toute la table (annotate = une par groupe)"""
    from django.db.models import Max
    return Entite.objects.aggregate(nb=Count("id"), pk_max=Max("id"))


def q16_execution_moyennes():
    """Q16. Hits@10 moyen par stratégie et taux de rareté (Avg, séance 8)"""
    from experiences.models import Execution
    return list(Execution.objects.filter(statut="terminee")
                .values("experience__taux_rarete", "experience__strategie")
                .annotate(h10=Avg("hits10"))
                .order_by("experience__taux_rarete", "experience__strategie")[:4])


REQUETES = [q01_filter_simple, q02_exclude, q03_get, q04_villes_de_l_ouest,
            q05_regions_cacao, q06_marches_cacao, q07_recherche_icontains,
            q08_in_et_ordre, q09_q_objects, q10_faits_par_relation, q11_degres,
            q12_exists_et_count, q13_n_plus_1, q14_prefetch, q15_aggregate,
            q16_execution_moyennes]
