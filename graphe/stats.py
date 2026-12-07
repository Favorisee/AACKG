"""
Statistiques de la page d'accueil (consigne du professeur).

Chaque statistique est une petite fonction qui prend une version `v` du graphe
et renvoie (nom de la colonne, [(modalité, effectif), ...]).
Elles sont écrites avec l'ORM de Django (values + annotate + Count = GROUP BY) :
la page d'accueil affiche aussi leur code source (inspect.getsource), pour
apprendre à écrire ces requêtes.

tableau_frequences() transforme [(modalité, effectif)] en tableau de fréquences
(effectif, fréquence en %, fréquence cumulée en %).
"""
import inspect
from collections import Counter

from django.db.models import Count, Q

from .models import Entite


def tableau_frequences(lignes):
    """[(modalité, n)] -> lignes enrichies + total."""
    lignes = list(lignes)
    total = sum(n for _, n in lignes)
    maxi = max((n for _, n in lignes), default=0)
    cumul, resultat = 0, []
    for modalite, n in lignes:
        cumul += n
        resultat.append({
            "modalite": modalite,
            "n": n,
            "pct": 100 * n / total if total else 0,
            "cumul": 100 * cumul / total if total else 0,
            "rel": round(100 * n / maxi) if maxi else 0,   # longueur de la barre
        })
    return {"lignes": resultat, "total": total}


def tableau_croise(colonne, series, cellules):
    """Tableau à double entrée (statistique « cluster »).

    cellules : [(categorie, serie, effectif)].
    Résultat : lignes (une par catégorie, une valeur par série), totaux de colonnes.
    """
    cats, totaux_cat, totaux_ser = {}, Counter(), Counter()
    for cat, ser, n in cellules:
        cats.setdefault(cat, Counter())[ser] += n
        totaux_cat[cat] += n
        totaux_ser[ser] += n
    ordre_cat = sorted(cats, key=lambda c: (-totaux_cat[c], str(c)))
    ordre_ser = sorted(totaux_ser, key=lambda x: (-totaux_ser[x], str(x)))
    total = sum(totaux_cat.values())
    lignes = [{"modalite": c,
               "valeurs": [cats[c][x] for x in ordre_ser],
               "total": totaux_cat[c],
               "pct": 100 * totaux_cat[c] / total if total else 0}
              for c in ordre_cat]
    return {"series": ordre_ser, "lignes": lignes, "total": total,
            "totaux_series": [totaux_ser[x] for x in ordre_ser]}


# ---------------------------------------------------------------- les statistiques
def faits_par_relation(v):
    """Nombre de faits par relation"""
    q = (v.faits.values("relation__code")
         .annotate(n=Count("id")).order_by("-n", "relation__code"))
    return "Relation", [(r["relation__code"], r["n"]) for r in q]


def entites_par_type(v):
    """Nombre d'entités par type"""
    q = (Entite.objects.values("type__libelle")
         .annotate(n=Count("id")).order_by("-n", "type__libelle"))
    return "Type d'entité", [(r["type__libelle"], r["n"]) for r in q]


def entites_reelles_fictives(v):
    """Entités réelles ou construites pour le cours"""
    q = Entite.objects.values("fictive").annotate(n=Count("id")).order_by("fictive")
    return "Nature", [("Construite pour le cours" if r["fictive"] else "Réelle", r["n"])
                      for r in q]


def faits_par_source(v):
    """Nombre de faits par source (provenance)"""
    q = (v.faits.values("source")
         .annotate(n=Count("id")).order_by("-n", "source"))
    return "Source", [(r["source"] or "(non renseignée)", r["n"]) for r in q]


def villes_par_region(v):
    """Nombre de villes par région (relation située dans)"""
    q = (v.faits.filter(relation__code="situee_dans")
         .values("objet__nom").annotate(n=Count("id"))
         .order_by("-n", "objet__nom"))
    return "Région", [(r["objet__nom"], r["n"]) for r in q]


def marches_par_region(v):
    """Nombre de marchés par région : on suit DEUX flèches du graphe
    (marché -> ville -> région). Les conditions d'un même filter() portent sur
    le même fait, d'où le parcours de chemin."""
    q = (v.faits.filter(relation__code="se_tient_a",
                        objet__faits_sortants__relation__code="situee_dans",
                        objet__faits_sortants__version=v)
         .values("objet__faits_sortants__objet__nom")
         .annotate(n=Count("id", distinct=True))
         .order_by("-n", "objet__faits_sortants__objet__nom"))
    return "Région", [(r["objet__faits_sortants__objet__nom"], r["n"]) for r in q]


def marches_par_produit(v):
    """Nombre de marchés qui vendent chaque produit (relation vend)"""
    q = (v.faits.filter(relation__code="vend")
         .values("objet__nom").annotate(n=Count("id"))
         .order_by("-n", "objet__nom"))
    return "Produit", [(r["objet__nom"], r["n"]) for r in q]


def regions_par_produit_principal(v):
    """Nombre de régions pour lesquelles le produit est un produit principal"""
    q = (v.faits.filter(relation__code="produit_principal")
         .values("objet__nom").annotate(n=Count("id"))
         .order_by("-n", "objet__nom"))
    return "Produit", [(r["objet__nom"], r["n"]) for r in q]


def produits_par_filiere(v):
    """Nombre de produits par filière (relation appartient à)"""
    q = (v.faits.filter(relation__code="appartient_a")
         .values("objet__nom").annotate(n=Count("id"))
         .order_by("-n", "objet__nom"))
    return "Filière", [(r["objet__nom"], r["n"]) for r in q]


def entites_les_plus_connectees(v):
    """Les 15 entités de plus fort degré (faits sortants + faits entrants)"""
    q = (Entite.objects
         .annotate(degre=Count("faits_sortants", filter=Q(faits_sortants__version=v), distinct=True)
                   + Count("faits_entrants", filter=Q(faits_entrants__version=v), distinct=True))
         .order_by("-degre", "nom")[:15])
    return "Entité (degré)", [(e.nom, e.degre) for e in q]


def distribution_des_degres(v):
    """Distribution du degré : combien d'entités ont 1 fait, 2 faits, 3 faits..."""
    degres = (Entite.objects
              .annotate(degre=Count("faits_sortants", filter=Q(faits_sortants__version=v), distinct=True)
                        + Count("faits_entrants", filter=Q(faits_entrants__version=v), distinct=True))
              .values_list("degre", flat=True))
    comptes = Counter(d for d in degres if d > 0)
    return "Degré", [(f"{d} fait(s)", comptes[d]) for d in sorted(comptes)]


# ---------------------------------------------------------------- statistiques CROISÉES (cluster)
# Ces fonctions renvoient (colonne, [(catégorie, série, effectif)]) : lignes à 3 éléments au lieu de 2.
def entites_type_nature(v):
    """Entités par type, selon qu'elles sont réelles ou construites pour le cours (cluster)"""
    q = Entite.objects.values("type__libelle", "fictive").annotate(n=Count("id"))
    return "Type d'entité", [(r["type__libelle"],
                              "Fictive" if r["fictive"] else "Réelle", r["n"]) for r in q]


def faits_relation_nature(v):
    """Faits par relation, selon que le sujet est réel ou fictif (cluster)"""
    q = v.faits.values("relation__code", "sujet__fictive").annotate(n=Count("id"))
    return "Relation", [(r["relation__code"],
                         "Sujet fictif" if r["sujet__fictive"] else "Sujet réel", r["n"])
                        for r in q]


def produits_principaux_filiere(v):
    """Produits principaux de chaque région, selon la filière du produit (cluster).
    Chemin : région -produit_principal-> produit -appartient_a-> filière."""
    q = (v.faits.filter(relation__code="produit_principal",
                        objet__faits_sortants__relation__code="appartient_a",
                        objet__faits_sortants__version=v)
         .values("sujet__nom", "objet__faits_sortants__objet__nom")
         .annotate(n=Count("id", distinct=True)))
    return "Région", [(r["sujet__nom"], r["objet__faits_sortants__objet__nom"], r["n"]) for r in q]


def ventes_region_filiere(v):
    """Ventes (faits « vend ») par région, selon la filière du produit (cluster).
    Chemin de 4 flèches : marché -> ville -> région  et  produit -> filière."""
    p_marche = "sujet__faits_sortants"                     # marché -> ville
    p_ville = "sujet__faits_sortants__objet__faits_sortants"   # ville -> région
    p_prod = "objet__faits_sortants"                       # produit -> filière
    q = (v.faits.filter(relation__code="vend",
                        **{p_marche + "__relation__code": "se_tient_a",
                           p_marche + "__version": v,
                           p_ville + "__relation__code": "situee_dans",
                           p_ville + "__version": v,
                           p_prod + "__relation__code": "appartient_a",
                           p_prod + "__version": v})
         .values(p_ville + "__objet__nom", p_prod + "__objet__nom")
         .annotate(n=Count("id", distinct=True)))
    return "Région", [(r[p_ville + "__objet__nom"], r[p_prod + "__objet__nom"], r["n"]) for r in q]


# code -> (libellé affiché dans le menu, fonction)
STATS = {
    "relations": ("Faits par relation", faits_par_relation),
    "types": ("Entités par type", entites_par_type),
    "nature": ("Entités réelles / fictives", entites_reelles_fictives),
    "sources": ("Faits par source", faits_par_source),
    "villes_region": ("Villes par région", villes_par_region),
    "marches_region": ("Marchés par région (chemin de 2 flèches)", marches_par_region),
    "marches_produit": ("Marchés vendant chaque produit", marches_par_produit),
    "produit_principal": ("Régions par produit principal", regions_par_produit_principal),
    "filieres": ("Produits par filière", produits_par_filiere),
    "top_degres": ("15 entités les plus connectées", entites_les_plus_connectees),
    "distribution_degres": ("Distribution des degrés", distribution_des_degres),
    # --- croisées : barres groupées (cluster) ou empilées
    "types_nature": ("[Cluster] Entités par type × réelle/fictive", entites_type_nature),
    "relations_nature": ("[Cluster] Faits par relation × sujet réel/fictif", faits_relation_nature),
    "principaux_filiere": ("[Cluster] Produits principaux par région × filière", produits_principaux_filiere),
    "ventes_region_filiere": ("[Cluster] Ventes par région × filière du produit", ventes_region_filiere),
}


TYPES_SIMPLE = [("barres", "Barres verticales"), ("barres_h", "Barres horizontales"),
                ("camembert", "Camembert"), ("courbe", "Courbe")]
TYPES_CROISE = [("groupees", "Barres groupées (cluster)"), ("groupees_h", "Barres groupées horizontales"),
                ("empilees", "Barres empilées"), ("empilees_h", "Barres empilées horizontales")]


def calculer(code, version):
    """Exécute la statistique `code` : dictionnaire prêt pour le gabarit ET pour le graphique.

    `kind` vaut "simple" (une variable) ou "croise" (deux variables : cluster).
    `chart` contient exactement ce que le composant JavaScript dessine.
    """
    if code not in STATS:
        code = "relations"
    libelle, fonction = STATS[code]
    colonne, lignes_brutes = fonction(version)
    lignes_brutes = list(lignes_brutes)
    if lignes_brutes and len(lignes_brutes[0]) == 3:   # (catégorie, série, effectif) : croisée
        res = tableau_croise(colonne, None, lignes_brutes)
        res["kind"] = "croise"
        res["chart"] = {
            "categories": [str(l["modalite"]) for l in res["lignes"]],
            "series": [{"nom": str(nom), "valeurs": [l["valeurs"][i] for l in res["lignes"]]}
                       for i, nom in enumerate(res["series"])],
        }
        res["type_defaut"] = "groupees_h" if len(res["lignes"]) > 8 else "groupees"
    else:
        res = tableau_frequences(lignes_brutes)
        res["kind"] = "simple"
        res["chart"] = {
            "categories": [str(l["modalite"]) for l in res["lignes"]],
            "series": [{"nom": "Effectif", "valeurs": [l["n"] for l in res["lignes"]]}],
        }
        if code == "distribution_degres":
            res["type_defaut"] = "barres"
        else:
            res["type_defaut"] = "barres_h" if len(res["lignes"]) > 8 else "barres"
    res["types_graphiques"] = TYPES_CROISE if res["kind"] == "croise" else TYPES_SIMPLE
    res["chart"]["titre"] = libelle
    res["chart"]["colonne"] = colonne
    res["chart"]["source"] = f"AACKG, version {version.code} (empreinte {version.empreinte[:12]})"
    res.update(code=code, titre=libelle, colonne=colonne,
               question=fonction.__doc__, source_orm=inspect.getsource(fonction))
    return res
