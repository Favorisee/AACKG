from django.contrib import admin

from .models import Entite, Fait, Regle, Relation, TypeEntite, VersionGraphe


@admin.register(Entite)
class EntiteAdmin(admin.ModelAdmin):
    list_display = ("nom", "type", "fictive", "uri")
    list_filter = ("type", "fictive")
    search_fields = ("nom",)          # indispensable pour autocomplete_fields de FaitAdmin


@admin.register(Fait)
class FaitAdmin(admin.ModelAdmin):
    list_display = ("sujet", "relation", "objet", "valeur", "source")
    list_filter = ("version", "relation")
    search_fields = ("sujet__nom", "objet__nom")
    autocomplete_fields = ("sujet", "objet")
    list_select_related = ("sujet", "relation", "objet", "version")

    # lecture seule si la version est gelée (séance 3)
    def has_change_permission(self, request, obj=None):
        return (not (obj and obj.version.gelee)
                and super().has_change_permission(request, obj))

    def has_delete_permission(self, request, obj=None):
        return (not (obj and obj.version.gelee)
                and super().has_delete_permission(request, obj))


@admin.register(VersionGraphe)
class VersionGrapheAdmin(admin.ModelAdmin):
    list_display = ("code", "gelee", "empreinte")


@admin.register(Regle)
class RegleAdmin(admin.ModelAdmin):
    list_display = ("relation", "type_sujet", "type_objet", "max_objets", "active")
    list_filter = ("active",)


admin.site.register([TypeEntite, Relation])
