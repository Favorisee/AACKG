"""Plan des adresses de l'application graphe (séance 5). Noms : graphe:<nom>"""
from django.urls import path

from . import views

app_name = "graphe"          # crée l'espace de noms : {% url 'graphe:entite' pk %}
urlpatterns = [
    path("", views.accueil, name="accueil"),
    path("entites/", views.entites, name="entites"),
    path("entites/<int:pk>/", views.entite_detail, name="entite"),
    path("statistiques/", views.statistiques, name="statistiques"),
    path("regles/", views.regles, name="regles"),
    path("regles/nouvelle/", views.regle_creer, name="regle_creer"),
    path("regles/<int:pk>/modifier/", views.regle_modifier, name="regle_modifier"),
    path("regles/<int:pk>/supprimer/", views.regle_supprimer, name="regle_supprimer"),
    path("export/regles.ttl", views.export_regles_shacl, name="export_shacl"),
    path("projet/", views.projet, name="projet"),
    path("faits/", views.faits, name="faits"),
    path("versions/", views.VersionListView.as_view(), name="versions"),
    path("versions/<str:code>/", views.VersionDetailView.as_view(), name="version"),
    path("http/", views.demo_http, name="http"),
    path("http/code/<int:code>/", views.demo_code, name="http_code"),
    path("versions/<str:code>/rapport/", views.rapport_validation, name="rapport"),
    path("export/graphe.ttl", views.export_turtle, name="export_turtle"),
    path("stats/fragment/", views.stat_fragment, name="stat_fragment"),
    path("api/stats/<str:code>/", views.api_stat, name="api_stat"),
    path("export/stats/<str:code>.csv", views.export_stat_csv, name="export_stat_csv"),
    path("api/graphe/", views.api_graphe, name="api_graphe"),
    path("orm/", views.fiche_orm, name="orm"),
]
