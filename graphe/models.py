from django.db import models
from django.core.exceptions import ValidationError
from django.db.models import F, Q

class TypeEntite(models.Model):
    code = models.SlugField(max_length=30, unique=True)  # site
    libelle = models.CharField(max_length=60)            # Site agricole
    def __str__(self):
        return self.libelle
class Entite(models.Model):
    nom = models.CharField(max_length=120, unique=True)
    type = models.ForeignKey(TypeEntite, on_delete=models.PROTECT,
                             related_name="entites")
    fictive = models.BooleanField(default=False)
    uri = models.URLField("URI externe", blank=True)
    def __str__(self):
        return self.nom
class Relation(models.Model):
    code = models.SlugField(max_length=40, unique=True)  # situee_dans
    libelle = models.CharField(max_length=80)            # située dans

    def __str__(self):
        # affiche le libellé lisible, sinon le code (cas des relations importées d'un CSV)
        return self.libelle or self.code.replace("_", " ")


class VersionGraphe(models.Model):
    code = models.CharField(max_length=20, unique=True)   # v1.0
    gelee = models.BooleanField(default=False)
    empreinte = models.CharField(max_length=64, blank=True)

    def __str__(self):
        return self.code

class Fait(models.Model):
    version = models.ForeignKey(VersionGraphe, on_delete=models.PROTECT,
                                related_name="faits")
    sujet = models.ForeignKey(Entite, on_delete=models.PROTECT,
                              related_name="faits_sortants")
    relation = models.ForeignKey(Relation, on_delete=models.PROTECT)
    objet = models.ForeignKey(Entite, on_delete=models.PROTECT, null=True,
                              blank=True, related_name="faits_entrants")
    valeur = models.CharField("valeur littérale", max_length=200, blank=True)
    source = models.CharField(max_length=120, blank=True)
    class Meta:
        constraints = [
            models.UniqueConstraint(name="fait_unique", fields=[
                "version", "sujet", "relation", "objet", "valeur"]),
            models.CheckConstraint(name="fait_sans_boucle",
                condition=~Q(sujet=F("objet"))),
            models.CheckConstraint(name="objet_ou_valeur", condition=
                (Q(objet__isnull=False) & Q(valeur=""))
                | (Q(objet__isnull=True) & ~Q(valeur=""))),
        ]
    def __str__(self):
        # S4 : print(fait) montre (sujet, relation, objet-ou-valeur)
        return f"{self.sujet} {self.relation} {self.objet or self.valeur}"

    def save(self, *args, **kwargs):
        if self.version.gelee:
            raise ValidationError(
                "Version gelée : ses faits ne "
                "peuvent plus être modifiés.")
        super().save(*args, **kwargs)
    def delete(self, *args, **kwargs):
        if self.version.gelee:
            raise ValidationError(
                "Version gelée : suppression "
                "interdite.")
        return super().delete(*args, **kwargs)


class Regle(models.Model):
    """Règle de contrôle inspirée de SHACL (séance 6).

    SHACL            -> champ Django
    sh:targetClass   -> type_sujet   (les sujets concernés)
    sh:path          -> relation     (la relation contrôlée)
    sh:class         -> type_objet   (type attendu de l'objet)
    sh:maxCount      -> max_objets   (nombre maximal d'objets)
    """
    relation = models.ForeignKey(Relation, on_delete=models.CASCADE,
                                 related_name="regles")
    type_sujet = models.ForeignKey(TypeEntite, on_delete=models.PROTECT,
                                   related_name="+")   # "+" : pas de chemin inverse
    type_objet = models.ForeignKey(TypeEntite, on_delete=models.PROTECT,
                                   related_name="+")
    max_objets = models.PositiveSmallIntegerField(null=True, blank=True)
    active = models.BooleanField(default=True)   # désactiver sans supprimer

    class Meta:
        constraints = [models.UniqueConstraint(
            fields=["relation"], name="une_regle_par_relation")]
        verbose_name = "règle de contrôle"
        verbose_name_plural = "règles de contrôle"

    def __str__(self):
        return f"{self.relation} : {self.type_sujet} vers {self.type_objet}"
