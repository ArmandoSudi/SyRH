"""The module Formation. See specs/2026-12-28-training-catalogue.

A training (Formation) and an organisation (Organisme) are each one row for good, corrected in
place; one no longer used is taken out of the catalogue with `actif`, never deleted (D5).
"""

import re

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower

from apps.agents.models import PHONE_HELP, PHONE_PATTERN, phone_ok
from apps.core.models import NO_DELETE, BaseModel
from apps.registres.models import NonSupprimable

INTITULE_PRIS = "Cette formation est déjà au catalogue."
FORMATION_RENSEIGNEE = "L'intitulé et le domaine sont obligatoires."
HEURES_MAX = 5000
HEURES_BORNES = "La durée va de 1 à 5 000 heures."
ORGANISME_EXISTE = "Un organisme porte déjà ce nom dans cette ville."
ORGANISME_RENSEIGNE = "Le nom, la ville et le pays sont obligatoires."
TYPE_INCONNU = "Type d'organisme inconnu."
PAYS = "RD Congo"


def net(texte: str | None) -> str:
    """Without the spaces typed by mistake."""
    return " ".join((texte or "").split())


class Formation(NonSupprimable, BaseModel):
    """A training of the catalogue (D1)."""

    module = "formation"

    intitule = models.CharField("intitulé", max_length=200)
    domaine = models.CharField("domaine", max_length=80)
    objectifs = models.TextField("objectifs", max_length=1000, blank=True)
    competences = models.TextField("compétences acquises", max_length=1000, blank=True)
    duree_heures = models.PositiveSmallIntegerField(
        "durée habituelle (heures)", null=True, blank=True
    )
    actif = models.BooleanField("au catalogue", default=True)

    class Meta:
        verbose_name = "formation"
        verbose_name_plural = "formations"
        ordering = ["intitule", "pk"]
        default_permissions = NO_DELETE
        constraints = [
            models.UniqueConstraint(
                Lower("intitule"), name="formation_intitule_unique",
                violation_error_message=INTITULE_PRIS,
            ),
            models.CheckConstraint(
                condition=Q(intitule__regex=r"\S", domaine__regex=r"\S"),
                name="formation_renseignee", violation_error_message=FORMATION_RENSEIGNEE,
            ),
            models.CheckConstraint(
                condition=Q(duree_heures__isnull=True) | Q(duree_heures__range=(1, HEURES_MAX)),
                name="formation_duree_bornee", violation_error_message=HEURES_BORNES,
            ),
        ]  # fmt: skip

    def __str__(self):
        return self.intitule

    def normalise(self) -> None:
        self.intitule, self.domaine = net(self.intitule), net(self.domaine)
        self.objectifs, self.competences = self.objectifs.strip(), self.competences.strip()
        # The first spelling of a field is kept, so that its trainings stay together (D2).
        autres = Formation.objects.filter(domaine__iexact=self.domaine).exclude(pk=self.pk)
        self.domaine = autres.values_list("domaine", flat=True).first() or self.domaine

    def clean(self):
        super().clean()
        self.normalise()

    def save(self, **kwargs):
        self.normalise()
        super().save(**kwargs)


class TypeOrganisme(models.TextChoices):
    INTERNE = "interne", "Interne"
    PUBLIC = "public", "Public"
    PRIVE = "prive", "Privé"
    INTERNATIONAL = "international", "International"


class Organisme(NonSupprimable, BaseModel):
    """Who gives trainings, the ARPTC itself included (D3)."""

    module = "formation"

    nom = models.CharField("nom", max_length=150)
    type = models.CharField("type", max_length=20, choices=TypeOrganisme.choices)
    ville = models.CharField("ville", max_length=100)
    pays = models.CharField("pays", max_length=80, default=PAYS)
    contact = models.CharField("personne à contacter", max_length=150, blank=True)
    telephone = models.CharField("téléphone", max_length=20, blank=True, help_text=PHONE_HELP)
    courriel = models.EmailField("courriel", blank=True)
    actif = models.BooleanField("au catalogue", default=True)

    class Meta:
        verbose_name = "organisme de formation"
        verbose_name_plural = "organismes de formation"
        ordering = ["nom", "ville", "pk"]
        default_permissions = NO_DELETE
        constraints = [
            models.UniqueConstraint(
                Lower("nom"), Lower("ville"), name="organisme_nom_unique_par_ville",
                violation_error_message=ORGANISME_EXISTE,
            ),
            models.CheckConstraint(
                condition=Q(nom__regex=r"\S", ville__regex=r"\S", pays__regex=r"\S"),
                name="organisme_renseigne", violation_error_message=ORGANISME_RENSEIGNE,
            ),
            models.CheckConstraint(
                condition=Q(type__in=TypeOrganisme.values), name="organisme_type_connu",
                violation_error_message=TYPE_INCONNU,
            ),
            models.CheckConstraint(
                condition=Q(telephone="") | phone_ok("telephone"),
                name="organisme_telephone_valide", violation_error_message=PHONE_HELP,
            ),
        ]  # fmt: skip

    def __str__(self):
        return f"{self.nom}, {self.ville}"

    def normalise(self) -> None:
        for name in ("nom", "ville", "pays", "contact", "telephone"):
            setattr(self, name, net(getattr(self, name)))
        self.courriel = (self.courriel or "").strip().lower()

    def clean(self):
        super().clean()
        self.normalise()
        if self.telephone and not re.fullmatch(PHONE_PATTERN, self.telephone):
            raise ValidationError({"telephone": [PHONE_HELP]})

    def save(self, **kwargs):
        self.normalise()
        super().save(**kwargs)
