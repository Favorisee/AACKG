"""Adresses du projet : administration, comptes, expériences, graphe."""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("comptes/", include("django.contrib.auth.urls")),   # login/, logout/, password_change/...
    path("experiences/", include("experiences.urls")),
    path("", include("graphe.urls")),
]

