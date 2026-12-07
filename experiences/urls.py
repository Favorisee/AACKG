from django.urls import path

from . import views

app_name = "experiences"
urlpatterns = [
    path("", views.liste, name="liste"),
    path("nouvelle/", views.experience_creer, name="creer"),
    path("executions/<int:pk>/", views.execution_detail, name="detail"),
    path("executions/<int:pk>/lancer/", views.execution_lancer, name="lancer"),
    path("campagne/lancer/", views.campagne_lancer, name="campagne_lancer"),
    path("tableau/", views.tableau_de_bord, name="tableau"),
    path("conclusions/", views.conclusions, name="conclusions"),
    path("export/executions.csv", views.export_csv, name="export_csv"),
    path("api/resume/", views.api_resume, name="api_resume"),
]
