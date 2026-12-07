"""Formulaire de création d'une expérience (séance 7 + 6)."""
from django import forms

from graphe.models import Regle

from .models import Experience


class ExperienceForm(forms.ModelForm):
    class Meta:
        model = Experience
        fields = ["relation_cible", "strategie", "taux_rarete", "graine",
                  "nb_candidats", "budget_secondes"]
        labels = {"relation_cible": "Relation à prédire", "strategie": "Stratégie",
                  "taux_rarete": "Taux de rareté (%)", "graine": "Graine aléatoire",
                  "nb_candidats": "Nombre de candidats (k)",
                  "budget_secondes": "Budget de temps (secondes)"}

    def clean_relation_cible(self):
        rel = self.cleaned_data["relation_cible"]
        if not Regle.objects.filter(relation=rel, active=True).exists():
            raise forms.ValidationError("Aucune règle active pour cette relation.")
        return rel
