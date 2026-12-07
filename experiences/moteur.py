"""
Le MOTEUR d'expériences (séance 7) : fonctions PURES, sans accès à la base.
Mêmes entrées => mêmes sorties (reproductibilité).

Déroulé : masquer des faits -> générer des candidats par le voisinage ->
appliquer une stratégie -> mesurer (Hits@k, MRR, faux rejets, durée, mémoire).

Un « fait » est un triplet (sujet, relation, objet) d'identifiants.
"""
import random
import time
import tracemalloc
from collections import Counter, defaultdict

RESERVE = 30     # nombre de candidats générés avant traitement


class BudgetDepasse(Exception):
    """Le temps alloué à l'exécution est dépassé."""


def masquer(faits_cibles, taux, graine):
    """Tire `taux` % des faits à retrouver, de façon reproductible.

    random.Random(graine) est un générateur PRIVÉ : jamais random.seed() global,
    sinon un autre appel ailleurs changerait toute la suite.
    sorted() avant le tirage : l'ordre d'entrée ne compte plus.
    """
    rng = random.Random(graine)
    n = round(len(faits_cibles) * taux / 100)
    return rng.sample(sorted(faits_cibles), n)


def voisins(faits):
    """Graphe non orienté : sommet -> ensemble de ses voisins."""
    adj = defaultdict(set)
    for s, _, o in faits:
        adj[s].add(o)
        adj[o].add(s)
    return adj


def generer_candidats(adj, sujet, n=RESERVE):
    """Candidats par chemins de longueur 1, 2 et 3 depuis le sujet.
    Tri (-score, identifiant) : ordre déterministe en cas d'égalité."""
    score = Counter()
    for v in adj[sujet]:
        score[v] += 0.5                       # chemin de longueur 1
        for w in adj[v]:
            if w != sujet:
                score[w] += 1.0               # longueur 2
                for x in adj[w]:
                    if x not in (sujet, v):
                        score[x] += 0.25      # longueur 3
    classes = sorted(score.items(), key=lambda t: (-t[1], t[0]))
    return classes[:n]


def appliquer(strategie, candidats, viole, rng):
    """Applique l'une des 4 stratégies. Renvoie (liste ordonnée, nb retirés).

    aucune     : liste brute
    annotation : pénalité x0.5 pour les candidats qui violent la règle (rien n'est retiré)
    filtrage   : on retire les candidats qui violent la règle
    placebo    : on retire AUTANT de candidats, mais AU HASARD (le témoin)
    """
    if strategie == "aucune":
        return [e for e, _ in candidats], 0
    if strategie == "annotation":
        pond = [(e, sc * (0.5 if viole(e) else 1.0)) for e, sc in candidats]
        return [e for e, _ in sorted(pond, key=lambda t: (-t[1], t[0]))], 0
    a_retirer = [e for e, _ in candidats if viole(e)]
    if strategie == "filtrage":
        retires = set(a_retirer)
    elif strategie == "placebo":
        retires = set(rng.sample([e for e, _ in candidats], len(a_retirer)))
    else:
        raise ValueError(f"stratégie inconnue : {strategie}")
    return [e for e, _ in candidats if e not in retires], len(retires)


def executer(faits, types, relation, type_attendu, strategie, taux, graine,
             k=10, budget_s=60):
    """Une exécution complète. Renvoie le dictionnaire des mesures."""
    tracemalloc.start()
    t0 = time.perf_counter()
    rng = random.Random(graine + 1000)            # pour le placebo
    faits = set(faits)
    tests = masquer([f for f in faits if f[1] == relation], taux, graine)
    adj = voisins(faits - set(tests))             # le graphe SANS les faits masqués
    viole = lambda e: types[e] != type_attendu    # noqa: E731
    h1 = h10 = rr = faux = 0
    dif_total = dif_hits = 0                      # cas difficiles : sujet de degré <= 2
    for s, _, o in tests:
        if time.perf_counter() - t0 > budget_s:
            tracemalloc.stop()
            raise BudgetDepasse(f"budget de {budget_s} s dépassé")
        reserve = generer_candidats(adj, s)
        liste, _ = appliquer(strategie, reserve, viole, rng)
        top = liste[:k]
        rang = top.index(o) + 1 if o in top else None
        h1 += rang == 1
        h10 += rang is not None
        rr += 1 / rang if rang else 0
        faux += o not in liste and o in {e for e, _ in reserve}
        if len(adj[s]) <= 2:
            dif_total += 1
            dif_hits += rang is not None
    n = len(tests)
    _, pic = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return {"hits1": h1 / n, "hits10": h10 / n, "mrr": rr / n,
            "hits10_difficile": dif_hits / dif_total if dif_total else None,
            "faux_rejets": faux / n, "memoire_ko": pic // 1024,
            "duree_s": time.perf_counter() - t0}
