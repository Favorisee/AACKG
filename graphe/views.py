"""Vues de l'application graphe (séances 2, 4, 5, 6, 9 + accueil du projet)."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, Q
import csv

from django.http import (Http404, HttpResponse, HttpResponsePermanentRedirect,
                         HttpResponseRedirect, JsonResponse)
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST
from django.views.generic import DetailView, ListView

from . import requetes_orm, stats
from .forms import RegleForm
from .models import Entite, Fait, Regle, Relation, TypeEntite, VersionGraphe
from .services import (donnees_graphe, exporter_regles_shacl, exporter_turtle,
                       valider, version_courante)


# ---------------------------------------------------------------- accueil
def accueil(request):
    """Accueil : chiffres clés, statistique au choix (tableau de fréquences)
    et graphe de toute la base."""
    v = version_courante(request.GET.get("v"))
    contexte = {"version": v, "choix_stats": [(c, lib) for c, (lib, _) in stats.STATS.items()]}
    if v:
        code = request.GET.get("stat", "relations")
        contexte.update(
            nb_faits=v.faits.count(),
            nb_entites=Entite.objects.count(),
            nb_relations=v.faits.values("relation").distinct().count(),
            nb_types=TypeEntite.objects.count(),
            stat=stats.calculer(code, v),
            stat_code=code if code in stats.STATS else "relations",
            graphe=donnees_graphe(v),
        )
    return render(request, "graphe/accueil.html", contexte)


def stat_fragment(request):
    """Renvoie SEULEMENT le morceau de page d'une statistique (appelé par fetch)."""
    v = version_courante(request.GET.get("v"))
    if v is None:
        return HttpResponse("<p>Base vide.</p>")
    code = request.GET.get("stat", "relations")
    return render(request, "graphe/_stat.html", {
        "stat": stats.calculer(code, v), "version": v})


def _stat_en_json(res):
    return {"code": res["code"], "titre": res["titre"], "colonne": res["colonne"],
            "kind": res["kind"], "total": res["total"], "chart": res["chart"],
            "lignes": [{"modalite": str(l["modalite"]),
                        **({"valeurs": l["valeurs"], "total": l["total"]} if res["kind"] == "croise"
                           else {"n": l["n"], "pct": round(l["pct"], 2)})}
                       for l in res["lignes"]]}


def api_stat(request, code):
    """Même statistique au format JSON (pour un autre programme ou un test)."""
    v = version_courante(request.GET.get("v"))
    if v is None or code not in stats.STATS:
        return JsonResponse({"erreur": "statistique ou version inconnue"}, status=404)
    return JsonResponse(_stat_en_json(stats.calculer(code, v)),
                        json_dumps_params={"ensure_ascii": False})


def export_stat_csv(request, code):
    """Tableau de la statistique en CSV (séparateur ; pour Excel français)."""
    v = version_courante(request.GET.get("v"))
    if v is None or code not in stats.STATS:
        return HttpResponse("statistique inconnue", status=404)
    res = stats.calculer(code, v)
    rep = HttpResponse(content_type="text/csv; charset=utf-8")
    rep["Content-Disposition"] = f'attachment; filename="aackg_{code}_{v.code}.csv"'
    rep.write("\ufeff")                       # BOM : Excel reconnaît l'UTF-8
    w = csv.writer(rep, delimiter=";")
    if res["kind"] == "croise":
        w.writerow([res["colonne"], *res["series"], "Total"])
        for l in res["lignes"]:
            w.writerow([l["modalite"], *l["valeurs"], l["total"]])
        w.writerow(["Total", *res["totaux_series"], res["total"]])
    else:
        w.writerow([res["colonne"], "Effectif", "Frequence_%", "Cumul_%"])
        for l in res["lignes"]:
            w.writerow([l["modalite"], l["n"], f"{l['pct']:.1f}", f"{l['cumul']:.1f}"])
        w.writerow(["Total", res["total"], "100.0", ""])
    return rep


# ---------------------------------------------------------------- séance 5
def entites(request):
    """Liste : recherche (q), filtre par type, pagination à 25 (paramètres GET)."""
    q = request.GET.get("q", "").strip()
    type_code = request.GET.get("type", "")
    qs = Entite.objects.select_related("type").order_by("nom")
    if q:
        qs = qs.filter(nom__icontains=q)
    if type_code:
        qs = qs.filter(type__code=type_code)
    page = Paginator(qs, 25).get_page(request.GET.get("page"))
    return render(request, "graphe/entites.html", {
        "page": page, "q": q, "type_code": type_code,
        "types": TypeEntite.objects.all(),
    })


def entite_detail(request, pk):
    """Fiche d'une entité : faits sortants et entrants (404 si inconnue)."""
    e = get_object_or_404(Entite.objects.select_related("type"), pk=pk)
    sortants = e.faits_sortants.select_related("relation", "objet__type")
    entrants = e.faits_entrants.select_related("relation", "sujet__type")
    return render(request, "graphe/entite_detail.html",
                  {"e": e, "sortants": sortants, "entrants": entrants})


def statistiques(request):
    """Séance 4 : empreinte, faits par relation, 10 plus forts degrés."""
    v = version_courante(request.GET.get("v"))
    if v is None:
        return render(request, "graphe/statistiques.html", {"version": None})
    par_relation = (v.faits.values("relation__libelle", "relation__code")
                    .annotate(n=Count("id")).order_by("-n"))
    degres = (Entite.objects
              .annotate(degre=Count("faits_sortants", filter=Q(faits_sortants__version=v), distinct=True)
                        + Count("faits_entrants", filter=Q(faits_entrants__version=v), distinct=True))
              .order_by("-degre", "nom")[:10])
    return render(request, "graphe/statistiques.html", {
        "version": v, "par_relation": par_relation, "degres": degres,
        "versions": VersionGraphe.objects.all(),
        "nb_faits": v.faits.count()})


# ---------------------------------------------------------------- séance 6 + 9
@login_required
def regles(request):
    return render(request, "graphe/regles.html", {
        "regles": Regle.objects.select_related("relation", "type_sujet", "type_objet"),
        "versions": VersionGraphe.objects.all()})


@login_required
@permission_required("graphe.add_regle", raise_exception=True)   # anonyme 302, sans droit 403
def regle_creer(request):
    form = RegleForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Règle enregistrée.")
        return redirect("graphe:regles")      # POST -> redirection -> GET
    return render(request, "graphe/formulaire.html",
                  {"form": form, "titre": "Nouvelle règle"})


@login_required
def rapport_validation(request, code):
    v = get_object_or_404(VersionGraphe, code=code)
    violations = valider(v)
    return render(request, "graphe/rapport.html",
                  {"version": v, "violations": violations})


# ---------------------------------------------------------------- publication
def export_turtle(request):
    v = version_courante(request.GET.get("v"))
    if v is None:
        return HttpResponse("", content_type="text/turtle; charset=utf-8")
    return HttpResponse(exporter_turtle(v), content_type="text/turtle; charset=utf-8")


def api_graphe(request):
    v = version_courante(request.GET.get("v"))
    return JsonResponse(donnees_graphe(v) if v else {"noeuds": [], "aretes": []})


# ---------------------------------------------------------------- fiche ORM
def fiche_orm(request):
    """Exécute chaque requête de requetes_orm.py et montre son code."""
    import inspect
    lignes = []
    for f in requetes_orm.REQUETES:
        try:
            resultat = f()
        except Exception as exc:     # une requête ne doit pas casser la page
            resultat = f"(non exécutable ici : {exc})"
        lignes.append({"nom": f.__name__, "question": f.__doc__,
                       "code": inspect.getsource(f), "resultat": resultat})
    return render(request, "graphe/orm.html",
                  {"lignes": lignes, "intro": requetes_orm.__doc__})


# ---------------------------------------------------------------- page « le projet »
def projet(request):
    """Présentation du projet et plan de toutes les pages (séance par séance)."""
    return render(request, "graphe/projet.html")


# ---------------------------------------------------------------- séance 5 : faits et versions
def faits(request):
    """Liste des faits d'une version : filtres GET (version, relation, q) + pagination.
    select_related évite le problème N+1 (une seule requête SQL avec jointures)."""
    v = version_courante(request.GET.get("v"))
    relation = request.GET.get("relation", "")
    q = request.GET.get("q", "").strip()
    qs = Fait.objects.none()
    if v:
        qs = (v.faits.select_related("sujet", "relation", "objet")
              .order_by("sujet__nom", "relation__code", "objet__nom"))
        if relation:
            qs = qs.filter(relation__code=relation)
        if q:
            qs = qs.filter(Q(sujet__nom__icontains=q) | Q(objet__nom__icontains=q)
                           | Q(valeur__icontains=q))
    page = Paginator(qs, 30).get_page(request.GET.get("page"))
    return render(request, "graphe/faits.html", {
        "page": page, "version": v, "relation": relation, "q": q,
        "versions": VersionGraphe.objects.all(), "relations": Relation.objects.all()})


class VersionListView(ListView):
    """Vue générique (séance 5, bonus) : la liste des versions avec leur nombre de faits."""
    model = VersionGraphe
    template_name = "graphe/versions.html"
    context_object_name = "versions"

    def get_queryset(self):
        return VersionGraphe.objects.annotate(nb_faits=Count("faits")).order_by("-id")


class VersionDetailView(DetailView):
    """Vue générique : détail d'une version, retrouvée par son code (slug)."""
    model = VersionGraphe
    slug_field = "code"
    slug_url_kwarg = "code"
    template_name = "graphe/version_detail.html"
    context_object_name = "version"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["par_relation"] = (self.object.faits.values("relation__code")
                               .annotate(n=Count("id")).order_by("-n"))
        return ctx


# ---------------------------------------------------------------- séance 6 : modifier / supprimer une règle
@login_required
@permission_required("graphe.change_regle", raise_exception=True)
def regle_modifier(request, pk):
    regle = get_object_or_404(Regle, pk=pk)
    form = RegleForm(request.POST or None, instance=regle)   # instance = formulaire pré-rempli
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Règle modifiée.")
        return redirect("graphe:regles")
    return render(request, "graphe/formulaire.html",
                  {"form": form, "titre": f"Modifier la règle « {regle} »"})


@login_required
@permission_required("graphe.delete_regle", raise_exception=True)
@require_http_methods(["GET", "POST"])
def regle_supprimer(request, pk):
    """GET : page de confirmation ; POST : suppression effective (jamais en GET)."""
    regle = get_object_or_404(Regle, pk=pk)
    if request.method == "POST":
        regle.delete()
        messages.success(request, "Règle supprimée.")
        return redirect("graphe:regles")
    return render(request, "graphe/confirmer_suppression.html", {"regle": regle})


def export_regles_shacl(request):
    """Les règles actives au format SHACL (Turtle) : publication des contraintes."""
    return HttpResponse(exporter_regles_shacl(), content_type="text/turtle; charset=utf-8")


# ---------------------------------------------------------------- séance 2 : le protocole HTTP en direct
def demo_http(request):
    """Montre ce que le serveur reçoit : méthode, adresse, paramètres, en-têtes, cookies.
    GET et POST arrivent ici : la page se « répond » à elle-même."""
    entetes = {k: request.headers.get(k, "") for k in
               ("Host", "User-Agent", "Accept", "Accept-Language", "Referer")}
    donnees_post = {k: v for k, v in request.POST.items() if k != "csrfmiddlewaretoken"}
    return render(request, "graphe/http.html", {
        "methode": request.method, "chemin": request.path,
        "chemin_complet": request.get_full_path(),
        "get": request.GET.dict(), "post": donnees_post,
        "a_jeton_csrf": "csrfmiddlewaretoken" in request.POST,
        "entetes": entetes, "cookies": sorted(request.COOKIES),
        "utilisateur": request.user.username if request.user.is_authenticated else "(anonyme)",
        "securise": request.is_secure()})


def demo_code(request, code):
    """Provoque volontairement un code de statut HTTP pour l'observer."""
    if code == 200:
        return HttpResponse("200 OK : tout s'est bien passé.", content_type="text/plain; charset=utf-8")
    if code == 301:
        return HttpResponsePermanentRedirect(reverse("graphe:http"))
    if code == 302:
        return HttpResponseRedirect(reverse("graphe:http"))
    if code == 403:
        raise PermissionDenied
    if code == 404:
        raise Http404("Page de démonstration introuvable")
    return HttpResponse(f"Code {code} non géré par la démonstration.", status=400,
                        content_type="text/plain; charset=utf-8")
