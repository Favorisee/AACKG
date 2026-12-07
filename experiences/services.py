"""File d'attente en base et lancement des exécutions (séance 7)."""
from itertools import product

from django.db import transaction
from django.utils import timezone

from graphe.models import Entite, Regle, Relation, VersionGraphe

from . import moteur
from .models import Execution, Experience, Strategie

TAUX_DEFAUT = (25, 50, 75)


def prendre_suivante():
    """Réserve la prochaine exécution en attente.
    select_for_update(skip_locked=True) : deux processus parallèles (PostgreSQL)
    ne prennent jamais la même ligne."""
    with transaction.atomic():
        ex = (Execution.objects.select_for_update(skip_locked=True)
              .filter(statut=Execution.Statut.ATTENTE).order_by("id").first())
        if ex:
            ex.statut = Execution.Statut.COURS
            ex.debut = timezone.now()
            ex.save(update_fields=["statut", "debut"])
        return ex


def lancer(ex):
    """Exécute `ex`, enregistre mesures, paramètres figés et empreinte du graphe."""
    xp = ex.experience
    regle = Regle.objects.get(relation=xp.relation_cible, active=True)
    faits = list(xp.version.faits.filter(objet__isnull=False)
                 .values_list("sujet_id", "relation_id", "objet_id"))
    types = dict(Entite.objects.values_list("id", "type_id"))
    ex.parametres = {"strategie": xp.strategie, "taux": xp.taux_rarete,
                     "graine": xp.graine, "k": xp.nb_candidats,
                     "reserve": moteur.RESERVE}
    ex.empreinte_graphe = xp.version.empreinte
    try:
        m = moteur.executer(faits, types, xp.relation_cible_id,
                            regle.type_objet_id, xp.strategie, xp.taux_rarete,
                            xp.graine, k=xp.nb_candidats,
                            budget_s=xp.budget_secondes)
    except moteur.BudgetDepasse as e:
        ex.statut, ex.message = Execution.Statut.ECHEC, str(e)
    else:
        for champ, valeur in m.items():
            setattr(ex, champ, valeur)
        ex.statut = Execution.Statut.TERMINEE
    ex.fin = timezone.now()
    ex.save()
    return ex


def executer_en_attente(maximum=200):
    """Traite jusqu'à `maximum` exécutions. Renvoie la liste traitée."""
    traitees = []
    while len(traitees) < maximum:
        ex = prendre_suivante()
        if ex is None:
            break
        traitees.append(lancer(ex))
    return traitees


def creer_campagne(version, relation_code="situee_dans", taux=TAUX_DEFAUT,
                   graines=10, utilisateur=None):
    """Crée le plan factoriel 4 stratégies x taux x graines et met les exécutions
    en attente. Rejouable : une cellule existante n'est pas recréée.
    Renvoie le nombre d'expériences créées."""
    if not version.gelee:
        raise ValueError("Version non gelée.")
    rel = Relation.objects.get(code=relation_code)
    crees = 0
    with transaction.atomic():
        existantes = Experience.objects.count()
        for st, t, g in product(Strategie.values, taux, range(1, graines + 1)):
            xp, nouveau = Experience.objects.get_or_create(
                version=version, relation_cible=rel, strategie=st,
                taux_rarete=t, graine=g,
                defaults={"code": f"EXP-{existantes + crees + 1:03d}",
                          "creee_par": utilisateur})
            if nouveau:
                Execution.objects.create(experience=xp)
                crees += 1
    return crees
