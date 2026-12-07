"""
Logique métier de l'application graphe (séances 4 et 6).

Règle du cours : la logique va dans services.py, pas dans les vues ;
ainsi elle est réutilisable (commande, vue, test) et testable seule.
"""
import hashlib
from collections import Counter

from django.utils.text import slugify

from .models import Entite, Regle, VersionGraphe


# ---------------------------------------------------------------------------
# Séance 4 : l'empreinte SHA-256 d'une version du graphe
# ---------------------------------------------------------------------------
def empreinte(version):
    """Empreinte SHA-256 des faits d'une version (64 caractères hexadécimaux).

    Le tri (order_by) rend le résultat indépendant de l'ordre d'import :
    deux groupes qui importent le même fichier obtiennent la même empreinte.
    """
    h = hashlib.sha256()
    faits = (version.faits
             .order_by("sujet__nom", "relation__code", "objet__nom")
             .values_list("sujet__nom", "relation__code", "objet__nom"))
    for s, r, o in faits:
        h.update(f"{s}|{r}|{o}\n".encode("utf-8"))
    return h.hexdigest()


def version_courante(code=None):
    """La version demandée par son code, sinon la plus récente version gelée,
    sinon la plus récente version. None si la base est vide."""
    if code:
        return VersionGraphe.objects.filter(code=code).first()
    return (VersionGraphe.objects.filter(gelee=True).order_by("-id").first()
            or VersionGraphe.objects.order_by("-id").first())


# ---------------------------------------------------------------------------
# Séance 6 : le service de validation (rapport de violations)
# ---------------------------------------------------------------------------
def valider(version):
    """Contrôle les faits d'une version avec les règles actives.

    Retourne une liste de couples (objet_concerné, message).
    Trois sortes de violations :
      - le sujet n'a pas le type attendu ;
      - l'objet n'a pas le type attendu ;
      - le sujet a plus d'objets que le maximum autorisé.
    """
    regles = {r.relation_id: r for r in
              Regle.objects.filter(active=True)
              .select_related("type_sujet", "type_objet", "relation")}
    violations, compte = [], Counter()
    for f in version.faits.select_related("sujet__type", "objet__type", "relation"):
        r = regles.get(f.relation_id)
        if r is None:
            continue                      # pas de règle pour cette relation
        if f.sujet.type_id != r.type_sujet_id:
            violations.append(
                (f, f"le sujet devrait être de type {r.type_sujet}"))
        if f.objet is None or f.objet.type_id != r.type_objet_id:
            violations.append(
                (f, f"l'objet devrait être de type {r.type_objet}"))
        compte[(f.sujet, r)] += 1
    for (sujet, r), n in compte.items():
        if r.max_objets and n > r.max_objets:
            violations.append(
                (sujet, f"{n} objets pour « {r.relation} », maximum {r.max_objets}"))
    return violations


# ---------------------------------------------------------------------------
# Données du graphe complet (page d'accueil) et export RDF Turtle (séance 4)
# ---------------------------------------------------------------------------
def donnees_graphe(version):
    """Nœuds et arêtes de la version, prêts à être envoyés au navigateur."""
    from django.db.models import Count, Q
    from django.urls import reverse

    entites = (Entite.objects.select_related("type")
               .annotate(degre=Count("faits_sortants",
                                     filter=Q(faits_sortants__version=version),
                                     distinct=True)
                         + Count("faits_entrants",
                                 filter=Q(faits_entrants__version=version),
                                 distinct=True)))
    noeuds = [{
        "id": e.pk,
        "label": e.nom,
        "type": e.type.code,
        "type_libelle": e.type.libelle,
        "fictive": e.fictive,
        "degre": e.degre,
        "url": reverse("graphe:entite", args=[e.pk]),
    } for e in entites if e.degre > 0]       # une entité sans fait n'apparaît pas
    aretes = [{"from": s, "to": o, "relation": r}
              for s, o, r in version.faits
              .filter(objet__isnull=False)
              .values_list("sujet_id", "objet_id", "relation__code")]
    return {"noeuds": noeuds, "aretes": aretes}


def uri_ressource(nom):
    """aackg:<slug du nom> (règle du TD 3)."""
    return "aackg:" + slugify(nom)


def _lit(texte):
    return '"' + texte.replace("\\", "\\\\").replace('"', '\\"') + '"'


def exporter_turtle(version):
    """Le graphe d'une version au format RDF Turtle (texte)."""
    lignes = [
        "@prefix aackg: <https://aackg.issea.cm/ressource/> .",
        "@prefix voc:   <https://aackg.issea.cm/vocabulaire/> .",
        "@prefix rdfs:  <http://www.w3.org/2000/01/rdf-schema#> .",
        "@prefix owl:   <http://www.w3.org/2002/07/owl#> .",
        "",
        f"# Version {version.code} (empreinte {version.empreinte[:12] or 'non calculée'})",
        "",
    ]
    ids = set(version.faits.values_list("sujet_id", flat=True)) | set(
        version.faits.exclude(objet=None).values_list("objet_id", flat=True))
    for e in Entite.objects.filter(pk__in=ids).select_related("type").order_by("nom"):
        bloc = [f"{uri_ressource(e.nom)} a voc:{e.type.code} ;",
                f"    rdfs:label {_lit(e.nom)}@fr"]
        if e.uri:
            bloc[-1] += " ;"
            bloc.append(f"    owl:sameAs <{e.uri}>")
        lignes.extend(bloc)
        lignes[-1] += " ."
    lignes.append("")
    faits = (version.faits.select_related("sujet", "objet", "relation")
             .order_by("sujet__nom", "relation__code", "objet__nom"))
    for f in faits:
        cible = (uri_ressource(f.objet.nom) if f.objet_id else _lit(f.valeur))
        lignes.append(f"{uri_ressource(f.sujet.nom)} voc:{f.relation.code} {cible} .")
    return "\n".join(lignes) + "\n"


def exporter_regles_shacl():
    """Les règles actives en SHACL (Turtle). Une règle = une NodeShape :
    sujets du type voulu -> la relation doit viser le type voulu, au plus N fois."""
    lignes = [
        "@prefix sh:  <http://www.w3.org/ns/shacl#> .",
        "@prefix voc: <https://aackg.issea.cm/vocabulaire/> .",
        "",
    ]
    regles = (Regle.objects.filter(active=True)
              .select_related("relation", "type_sujet", "type_objet"))
    for r in regles:
        lignes += [
            f"voc:Forme_{r.relation.code} a sh:NodeShape ;",
            f"    sh:targetClass voc:{r.type_sujet.code} ;",
            "    sh:property [",
            f"        sh:path voc:{r.relation.code} ;",
            f"        sh:class voc:{r.type_objet.code}" + (" ;" if r.max_objets else ""),
        ]
        if r.max_objets:
            lignes.append(f"        sh:maxCount {r.max_objets}")
        lignes += ["    ] .", ""]
    if not regles:
        lignes.append("# Aucune règle active.")
    return "\n".join(lignes) + "\n"
