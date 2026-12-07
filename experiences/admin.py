from django.contrib import admin

from .models import Execution, Experience


@admin.register(Experience)
class ExperienceAdmin(admin.ModelAdmin):
    list_display = ("code", "version", "strategie", "taux_rarete", "graine")
    list_filter = ("strategie", "taux_rarete")


@admin.register(Execution)
class ExecutionAdmin(admin.ModelAdmin):
    list_display = ("experience", "statut", "hits10", "mrr", "duree_s")
    list_filter = ("statut", "experience__strategie")
    # paramètres figés, empreinte et mesures : jamais modifiables à la main
    readonly_fields = ("parametres", "empreinte_graphe", "debut", "fin", "duree_s",
                       "memoire_ko", "hits1", "hits10", "mrr", "hits10_difficile",
                       "faux_rejets")
