"""Analyse statistique des exécutions (séance 8).

Plan APPARIÉ : pour une même graine et un même taux, les 4 stratégies masquent
les mêmes villes ; on compare donc des DIFFÉRENCES par graine.
  - bootstrap  : intervalle de confiance à 95 % sans hypothèse de loi
  - permutation: test de l'écart moyen (changement de signe aléatoire)
  - Holm       : correction des p-valeurs pour 3 comparaisons
Toutes les graines aléatoires sont fixées : l'analyse est reproductible.
"""
import random
import statistics

from .models import Execution

STRATEGIES_COMPAREES = ("annotation", "filtrage", "placebo")


def paires(mesure, strategie, taux, reference="aucune"):
    """[(valeur stratégie, valeur référence)] pour chaque graine commune."""
    qs = (Execution.objects
          .filter(statut="terminee", experience__taux_rarete=taux,
                  experience__strategie__in=[strategie, reference])
          .values_list("experience__graine", "experience__strategie", mesure))
    par_graine = {}
    for g, st, v in qs:
        par_graine.setdefault(g, {})[st] = v
    return [(d[strategie], d[reference])
            for g, d in sorted(par_graine.items())
            if len(d) == 2 and None not in d.values()]


def bootstrap(diffs, b=2000, graine=0):
    """Intervalle bootstrap percentile à 95 % de la moyenne des écarts."""
    rng = random.Random(graine)
    moyennes = sorted(statistics.fmean(rng.choices(diffs, k=len(diffs)))
                      for _ in range(b))
    return moyennes[int(0.025 * b)], moyennes[int(0.975 * b) - 1]


def permutation(diffs, b=5000, graine=0):
    """p-valeur d'un test de permutation apparié (bilatéral)."""
    rng = random.Random(graine)
    obs = abs(statistics.fmean(diffs))
    extremes = sum(
        abs(statistics.fmean([d if rng.random() < 0.5 else -d for d in diffs]))
        >= obs - 1e-12
        for _ in range(b))
    return (extremes + 1) / (b + 1)


def holm(pvaleurs):
    """Correction de Holm : {nom: p} -> {nom: p ajustée}.
    >>> holm({"a": .01, "b": .04, "c": .03})  ->  a 0.03 ; c 0.06 ; b 0.06"""
    ordre = sorted(pvaleurs.items(), key=lambda t: t[1])
    m, ajustees, prec = len(ordre), {}, 0.0
    for i, (nom, p) in enumerate(ordre):
        prec = max(prec, min(1.0, (m - i) * p))
        ajustees[nom] = prec
    return ajustees


def comparer(mesure, taux):
    """Compare chaque stratégie à la référence pour un taux de rareté.
    Renvoie une liste de dictionnaires (écart, IC, p, p Holm)."""
    lignes, brutes = [], {}
    for st in STRATEGIES_COMPAREES:
        couples = paires(mesure, st, taux)
        if not couples:
            continue
        diffs = [a - b for a, b in couples]
        lo, hi = bootstrap(diffs)
        p = permutation(diffs)
        brutes[st] = p
        lignes.append({"strategie": st, "taux": taux, "n": len(diffs),
                       "ecart": statistics.fmean(diffs),
                       "ic_bas": lo, "ic_haut": hi, "p": p})
    ajustees = holm(brutes) if brutes else {}
    for l in lignes:
        l["p_holm"] = ajustees[l["strategie"]]
        l["significatif"] = l["p_holm"] < 0.05
    return lignes
