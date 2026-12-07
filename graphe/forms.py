"""Formulaires (séance 6). Un ModelForm déduit ses champs du modèle ;
clean() ajoute le contrôle métier sur plusieurs champs."""
from django import forms

from .models import Fait, Regle


class RegleForm(forms.ModelForm):
    class Meta:
        model = Regle
        fields = ["relation", "type_sujet", "type_objet", "max_objets", "active"]
        labels = {"type_sujet": "Type attendu du sujet",
                  "type_objet": "Type attendu de l'objet"}
        help_texts = {"max_objets":
                      "Laisser vide si le nombre d'objets n'est pas limité."}

    def clean(self):
        donnees = super().clean()
        rel = donnees.get("relation")
        ts, to = donnees.get("type_sujet"), donnees.get("type_objet")
        if rel and ts and to:
            # faits des versions GELÉES qui violeraient la règle proposée
            n = (Fait.objects.filter(relation=rel, version__gelee=True)
                 .exclude(sujet__type=ts, objet__type=to).count())
            if n:
                self.add_error(None, f"{n} fait(s) gelé(s) violeraient "
                                     "cette règle : vérifiez les types.")
        return donnees
