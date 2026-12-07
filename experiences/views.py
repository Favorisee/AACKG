"""Vues des résultats (séance 8) protégées par les rôles (séance 9)."""
import csv

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.db.models import Avg, Count
from django.http import HttpResponse, JsonResponse
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from graphe.models import VersionGraphe

from . import services
from .analyse import comparer
from .forms import ExperienceForm
from .models import Execution, Experience, Strategie

COULEURS = {"aucune": "#7f8c8d", "annotation": "#4a7fb5",
            "filtrage": "#3e8e41", "placebo": "#e0a526"}


def resume():
    """Moyennes par taux de rareté et par stratégie, calculées DANS la base
    (values = GROUP BY, annotate = agrégats), pas en boucle Python."""
    return (Execution.objects
            .filter(statut=Execution.Statut.TERMINEE)
            .values("experience__taux_rarete", "experience__strategie")
            .annotate(n=Count("id"), h1=Avg("hits1"), h10=Avg("hits10"),
                      mrr=Avg("mrr"), faux=Avg("faux_rejets"),
                      duree=Avg("duree_s"))
            .order_by("experience__taux_rarete", "experience__strategie"))


@login_required
def liste(request):
    """État de la campagne + liste filtrée (statut, stratégie, rareté) et paginée."""
    par_statut = (Execution.objects.values("statut").annotate(n=Count("id"))
                  .order_by("statut"))
    libelles = dict(Execution.Statut.choices)
    statuts = [(libelles[s["statut"]], s["n"]) for s in par_statut]
    f = {k: request.GET.get(k, "") for k in ("statut", "strategie", "taux")}
    qs = Execution.objects.select_related("experience").order_by("experience__code")
    if f["statut"]:
        qs = qs.filter(statut=f["statut"])
    if f["strategie"]:
        qs = qs.filter(experience__strategie=f["strategie"])
    if f["taux"].isdigit():
        qs = qs.filter(experience__taux_rarete=int(f["taux"]))
    page = Paginator(qs, 25).get_page(request.GET.get("page"))
    return render(request, "experiences/liste.html", {
        "statuts": statuts, "page": page, "f": f,
        "total": Execution.objects.count(),
        "choix_statut": Execution.Statut.choices, "choix_strategie": Strategie.choices,
        "versions": VersionGraphe.objects.filter(gelee=True)})


@login_required
@permission_required("experiences.add_experience", raise_exception=True)
def experience_creer(request):
    """Formulaire : crée UNE expérience et son exécution en attente."""
    version = VersionGraphe.objects.filter(gelee=True).order_by("-id").first()
    form = ExperienceForm(request.POST or None)
    if request.method == "POST" and form.is_valid() and version:
        xp = form.save(commit=False)
        xp.version, xp.creee_par = version, request.user
        xp.code = f"EXP-{Experience.objects.count() + 1:03d}"
        try:
            with transaction.atomic():      # sans atomic, l'erreur casserait la transaction
                xp.save()
        except IntegrityError:     # contrainte plan_unique : même cellule déjà dans le plan
            form.add_error(None, "Cette configuration existe déjà dans le plan.")
        else:
            ex = Execution.objects.create(experience=xp)
            messages.success(request, f"Expérience {xp.code} créée.")
            return redirect("experiences:detail", pk=ex.pk)
    if version is None:
        messages.error(request, "Aucune version gelée du graphe.")
    return render(request, "graphe/formulaire.html", {
        "form": form, "titre": "Nouvelle expérience"})


@login_required
def execution_detail(request, pk):
    ex = get_object_or_404(Execution.objects.select_related("experience__relation_cible",
                                                            "experience__version"), pk=pk)
    return render(request, "experiences/detail.html", {"ex": ex})


@login_required
@permission_required("experiences.add_experience", raise_exception=True)
@require_POST
def execution_lancer(request, pk):
    """Exécute maintenant UNE exécution en attente (POST uniquement)."""
    ex = get_object_or_404(Execution, pk=pk)
    if ex.statut != Execution.Statut.ATTENTE:
        messages.error(request, "Cette exécution n'est pas en attente.")
    else:
        ex.statut = Execution.Statut.COURS
        ex.save(update_fields=["statut"])
        services.lancer(ex)
        messages.success(request, f"{ex.experience.code} exécutée.")
    return redirect("experiences:detail", pk=pk)


@login_required
@permission_required("experiences.add_experience", raise_exception=True)
@require_POST            # une action qui modifie : jamais en GET
def campagne_lancer(request):
    """Crée (si besoin) la campagne de 120 expériences et exécute celles en attente."""
    version = VersionGraphe.objects.filter(gelee=True).order_by("-id").first()
    if version is None:
        messages.error(request, "Aucune version gelée du graphe.")
        return redirect("experiences:liste")
    crees = services.creer_campagne(version, utilisateur=request.user)
    traitees = services.executer_en_attente(200)
    messages.success(request, f"{crees} expérience(s) créée(s), "
                              f"{len(traitees)} exécution(s) traitée(s).")
    return redirect("experiences:liste")


@login_required
def tableau_de_bord(request):
    lignes = list(resume())
    taux = sorted({l["experience__taux_rarete"] for l in lignes})
    barres = []
    for i, t in enumerate(taux):
        for j, st in enumerate(Strategie.values):
            l = next((l for l in lignes
                      if l["experience__taux_rarete"] == t
                      and l["experience__strategie"] == st), None)
            if l:
                h = round(l["h10"] * 200)       # hauteur en pixels du graphique SVG
                barres.append({"x": 60 + i * 150 + j * 30, "y": 230 - h, "h": h,
                               "w": 26, "couleur": COULEURS[st],
                               "titre": f"{st}, {t} % : {l['h10']:.2f}"})
    etiquettes = [{"x": 60 + i * 150 + 60, "texte": f"{t} %"} for i, t in enumerate(taux)]
    graduations = [{"y": 230 - round(v * 200), "texte": f"{v:.2f}"}
                   for v in (0, 0.25, 0.5, 0.75, 1)]
    return render(request, "experiences/tableau.html", {
        "lignes": lignes, "barres": barres, "etiquettes": etiquettes,
        "graduations": graduations,
        "legende": [(st, COULEURS[st]) for st in Strategie.values],
        "tests": [(t, comparer("hits10", t)) for t in taux]})


def _construire_conclusions():
    """Textes des conclusions H1, H2, H3 calculés à partir des résultats."""
    par_taux = {t: {l["strategie"]: l for l in comparer("hits10", t)}
                for t in sorted(Execution.objects.filter(statut="terminee")
                                .values_list("experience__taux_rarete", flat=True)
                                .distinct())}
    if not par_taux:
        return None
    fmt = lambda x: f"{x:+.3f}".replace(".", ",")   # noqa: E731
    gains = {t: d["filtrage"]["ecart"] for t, d in par_taux.items() if "filtrage" in d}
    signif = [t for t, d in par_taux.items()
              if "filtrage" in d and d["filtrage"]["significatif"] and d["filtrage"]["ecart"] > 0]
    non_signif = [t for t in gains if t not in signif]
    h1 = ("Le filtrage améliore Hits@10 de "
          + " et ".join(f"{fmt(gains[t])} à {t} %" for t in signif)
          + " (p de Holm < 0,05)" if signif else "Le filtrage n'améliore significativement Hits@10 à aucun taux")
    if signif and non_signif:
        h1 += " ; non significatif à " + ", ".join(f"{t} %" for t in non_signif) + " après Holm"
    ordre = [gains[t] for t in sorted(gains)]
    croit = all(a < b for a, b in zip(ordre, ordre[1:])) and len(ordre) > 1
    h2 = ("Le gain croît avec la rareté (" + ", ".join(fmt(g) for g in ordre)
          + ") : les règles compensent le manque de données."
          if croit else "Le gain ne croît pas strictement avec la rareté ("
          + ", ".join(fmt(g) for g in ordre) + ").")
    plac = [d["placebo"] for d in par_taux.values() if "placebo" in d]
    plac_ok = plac and all(p["ecart"] < 0 and p["significatif"] for p in plac)
    h3 = ("Le placebo s'effondre (écarts de "
          + ", ".join(fmt(p["ecart"]) for p in plac)
          + ") : l'effet vient de la connaissance des règles, pas d'une liste plus courte."
          if plac_ok else "Le placebo ne se distingue pas nettement de la référence.")
    return {"h1": h1 + ".", "h2": h2, "h3": h3}


@login_required
def conclusions(request):
    return render(request, "experiences/conclusions.html",
                  {"c": _construire_conclusions()})


@login_required
@permission_required("experiences.exporter_resultats", raise_exception=True)
def export_csv(request):
    rep = HttpResponse(content_type="text/csv; charset=utf-8")
    rep["Content-Disposition"] = 'attachment; filename="executions.csv"'
    w = csv.writer(rep, delimiter=";")
    w.writerow(["code", "strategie", "taux", "graine", "hits1", "hits10",
                "mrr", "empreinte"])
    for ex in (Execution.objects.filter(statut="terminee")
               .select_related("experience").order_by("experience__code")):
        x = ex.experience
        w.writerow([x.code, x.strategie, x.taux_rarete, x.graine, ex.hits1,
                    ex.hits10, ex.mrr, ex.empreinte_graphe[:12]])
    return rep


@login_required
def api_resume(request):
    return JsonResponse({"resultats": list(resume())})
