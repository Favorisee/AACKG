import os

import rdflib
from django.db import transaction
from rdflib import OWL, RDF, RDFS, Literal

from graphe.models import Entite, Fait, Relation, TypeEntite, VersionGraphe

VOC = "https://aackg.issea.cm/vocabulaire/"
FICHIER = os.environ.get("FICHIER", "td3/dschang.ttl")
g = rdflib.Graph().parse(FICHIER)
code_version = os.environ.get("VERSION", "td3-rdf")


def local(iri):
    return str(iri).rsplit("/", 1)[-1]


def libelle(code):
    return code.replace("_", " ").capitalize()          # a_pour_stade -> "A pour stade"


# VersionGraphe du cours : code, gelee, empreinte (pas de description)
champs_version = {f.name for f in VersionGraphe._meta.get_fields()}
defaults_version = {"description": "Import Turtle du TD 3"} if "description" in champs_version else {}

with transaction.atomic():
    v, cree = VersionGraphe.objects.get_or_create(code=code_version, defaults=defaults_version)
    if not cree:
        raise SystemExit(f"La version {code_version} existe déjà.")

    # 1. Entités : pour chaque couple (s, t) de g.subject_objects(RDF.type),
    #    créer (get_or_create) le TypeEntite de code local(t), puis l'Entite de nom g.value(s, RDFS.label)
    #    et d'uri g.value(s, OWL.sameAs) ; ranger l'entité dans entites[s].
    entites = {}
    for s, t in g.subject_objects(RDF.type):
        type_entite, _ = TypeEntite.objects.get_or_create(
            code=local(t), defaults={"libelle": libelle(local(t))})
        nom = g.value(s, RDFS.label)            # Literal "Maïs"@fr ; str() -> "Maïs"
        same_as = g.value(s, OWL.sameAs)        # None si l'entité n'est pas alignée
        entite, _ = Entite.objects.get_or_create(
            nom=str(nom),
            defaults={"type": type_entite, "uri": str(same_as) if same_as else ""},
        )
        entites[s] = entite

    # 2. Faits : pour chaque triplet (s, p, o) dont p commence par VOC,
    #    créer la Relation de code local(p), puis un Fait avec objet=entites[o]
    #    (si o est une ressource) ou valeur=str(o) (si o est un Literal). Compter les faits dans n.
    n = 0
    for s, p, o in g:
        if not str(p).startswith(VOC):          # rdf:type, rdfs:label, owl:sameAs : déjà traités au bloc 1
            continue
        relation, _ = Relation.objects.get_or_create(
            code=local(p), defaults={"libelle": libelle(local(p))})
        if isinstance(o, Literal):              # "1.2"^^xsd:decimal, "mars"@fr  -> valeur
            Fait.objects.create(version=v, sujet=entites[s], relation=relation,
                                valeur=str(o), source=f"Import Turtle {os.path.basename(FICHIER)}")
        else:                                   # IRI d'une ressource             -> objet
            Fait.objects.create(version=v, sujet=entites[s], relation=relation,
                                objet=entites[o], source=f"Import Turtle {os.path.basename(FICHIER)}")
        n += 1

print(f"{len(g)} triplets lus ; {len(entites)} entités ; {n} faits créés dans {v.code}")
