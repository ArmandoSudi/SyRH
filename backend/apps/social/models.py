"""The module Social. See specs/2026-12-23-hospitals-providers.

A provider (Prestataire) is one row for good, corrected in place: price lists, vouchers and
invoices will all point to it (D5). Its agreements (Convention) are dated records (D7).
"""

import re
from datetime import date

from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import RangeOperators
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q, Value
from django.db.models.functions import Lower, Upper
from django.utils import timezone

from apps.agents.models import PHONE_HELP, PHONE_PATTERN, phone_ok
from apps.core.models import NO_DELETE, BaseModel
from apps.referentiels.models import DateRange, fr
from apps.registres.models import NonSupprimable

CODE_PRIS = "Un autre prestataire porte déjà ce code."
DOUBLON = "Un prestataire du même type porte déjà ce nom dans cette ville."
RENSEIGNE = "Le code, le nom et la ville sont obligatoires."
TYPE_INCONNU = "Type de prestataire inconnu."
FIN_AVANT_DEBUT = "La fin ne peut pas précéder le début."
CHEVAUCHE = "Ce prestataire a déjà une convention {periode}."
SANS_FIN = "La convention {periode} n'a pas de date de fin : donnez-lui en une d'abord."
CHEVAUCHENT = "Deux conventions d'un prestataire ne peuvent pas se chevaucher."
PRESTATAIRE_FIXE = "Une convention ne peut pas passer à un autre prestataire."


class TypePrestataire(models.TextChoices):
    """Fixed in the code: the later phases treat them differently (D2)."""

    HOPITAL = "hopital", "Hôpital"
    PHARMACIE = "pharmacie", "Pharmacie"
    LABORATOIRE = "laboratoire", "Laboratoire"
    OPTIQUE = "optique", "Optique"


class EtatConvention(models.TextChoices):
    """Worked out from the dates, never stored (D11)."""

    EN_VIGUEUR = "en_vigueur", "En vigueur"
    A_VENIR = "a_venir", "À venir"
    TERMINEE = "terminee", "Terminée"
    AUCUNE = "aucune", "Aucune"


EN_VIGUEUR = EtatConvention.EN_VIGUEUR


class Prestataire(NonSupprimable, BaseModel):
    """A hospital, pharmacy, laboratory or optician the ARPTC works with (D1 to D6)."""

    module = "social"

    type = models.CharField("type", max_length=20, choices=TypePrestataire.choices)
    code = models.CharField(
        "code", max_length=20, unique=True, error_messages={"unique": CODE_PRIS}
    )
    nom = models.CharField("nom", max_length=150)
    adresse = models.CharField(
        "adresse", max_length=200, blank=True, help_text="Avenue, numéro et commune."
    )
    ville = models.CharField("ville", max_length=100)
    contact = models.CharField("personne à contacter", max_length=150, blank=True)
    telephone = models.CharField("téléphone", max_length=20, blank=True, help_text=PHONE_HELP)
    courriel = models.EmailField("courriel", blank=True)

    class Meta:
        verbose_name = "prestataire"
        verbose_name_plural = "prestataires"
        ordering = ["nom", "ville", "pk"]
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=Q(type__in=TypePrestataire.values),
                name="prestataire_type_connu",
                violation_error_message=TYPE_INCONNU,
            ),
            models.CheckConstraint(
                condition=Q(code__regex=r"\S") & Q(nom__regex=r"\S") & Q(ville__regex=r"\S"),
                name="prestataire_renseigne",
                violation_error_message=RENSEIGNE,
            ),
            models.CheckConstraint(
                condition=Q(telephone="") | phone_ok("telephone"),
                name="prestataire_telephone_valide",
                violation_error_message=PHONE_HELP,
            ),
            # In capitals also for a write that skips save(), so that it stays unique (D3).
            models.CheckConstraint(
                condition=Q(code=Upper("code")), name="prestataire_code_en_capitales"
            ),
            models.UniqueConstraint(
                Lower("nom"),
                "type",
                Lower("ville"),
                name="prestataire_nom_unique_par_ville",
                violation_error_message=DOUBLON,
            ),
        ]

    def __str__(self):
        return f"{self.code} — {self.nom}"

    def normalise(self) -> None:
        self.code = (self.code or "").strip().upper()
        for name in ("nom", "adresse", "ville", "contact", "telephone"):
            setattr(self, name, " ".join((getattr(self, name) or "").split()))
        self.courriel = (self.courriel or "").strip().lower()

    def clean(self):
        super().clean()
        self.normalise()
        if self.telephone and not re.fullmatch(PHONE_PATTERN, self.telephone):
            raise ValidationError({"telephone": [PHONE_HELP]})

    def save(self, **kwargs):
        self.normalise()
        super().save(**kwargs)

    def convention_au(self, jour: date) -> "Convention | None":
        """The agreement that covers a day: the provider is under agreement when there is one
        (D8). Reads .all(), so a prefetch serves it."""
        return next((c for c in self.conventions.all() if c.etat(jour) == EN_VIGUEUR), None)

    def etat(self, jour: date | None = None) -> EtatConvention:
        """The state of its agreements on a day, today by default (D11)."""
        jour = jour or timezone.localdate()
        etats = {convention.etat(jour) for convention in self.conventions.all()}
        for etat in (EN_VIGUEUR, EtatConvention.A_VENIR, EtatConvention.TERMINEE):
            if etat in etats:
                return etat
        return EtatConvention.AUCUNE


class Convention(NonSupprimable, BaseModel):
    """An agreement with a provider (D7 to D10). date_fin is the last day covered, as on the
    signed paper; without one, it runs until one is entered."""

    module = "social"

    prestataire = models.ForeignKey(
        Prestataire,
        verbose_name="prestataire",
        on_delete=models.PROTECT,
        related_name="conventions",
    )
    numero = models.CharField("numéro", max_length=50, blank=True)
    date_debut = models.DateField("date de début", help_text="Premier jour couvert.")
    date_fin = models.DateField(
        "date de fin",
        null=True,
        blank=True,
        help_text="Dernier jour couvert. Vide si la convention n'a pas de fin.",
    )

    class Meta:
        verbose_name = "convention"
        verbose_name_plural = "conventions"
        ordering = ["prestataire", "-date_debut"]
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=Q(date_fin__isnull=True) | Q(date_fin__gte=F("date_debut")),
                name="convention_fin_apres_debut",
                violation_error_message=FIN_AVANT_DEBUT,
            ),
            ExclusionConstraint(
                name="convention_sans_chevauchement",
                expressions=[
                    ("prestataire", RangeOperators.EQUAL),
                    (
                        DateRange("date_debut", "date_fin", Value("[]")),
                        RangeOperators.OVERLAPS,
                    ),
                ],
                violation_error_message=CHEVAUCHENT,
            ),
        ]

    def __str__(self):
        nom = self.prestataire if self.prestataire_id else "?"
        numero = f"{self.numero} " if self.numero else ""
        return f"Convention {numero}{self.periode} — {nom}"

    @property
    def periode(self) -> str:
        debut = fr(self.date_debut) if self.date_debut else "?"
        return f"du {debut} au {fr(self.date_fin)}" if self.date_fin else f"depuis le {debut}"

    def etat(self, jour: date | None = None) -> EtatConvention:
        jour = jour or timezone.localdate()
        if jour < self.date_debut:
            return EtatConvention.A_VENIR
        if self.date_fin is not None and jour > self.date_fin:
            return EtatConvention.TERMINEE
        return EN_VIGUEUR

    def clean(self):
        super().clean()
        self.numero = " ".join((self.numero or "").split())
        self.check_prestataire()
        # Reported on its field before the exclusion constraint runs: a daterange whose end
        # precedes its start is a PostgreSQL error, not a message.
        if self.date_debut and self.date_fin and self.date_fin < self.date_debut:
            raise ValidationError({"date_fin": [FIN_AVANT_DEBUT]})
        self.check_chevauchement()

    def check_prestataire(self) -> None:
        if self.pk is None:
            return
        ancien = type(self)._base_manager.filter(pk=self.pk).values_list("prestataire_id")
        if ancien.exclude(prestataire=self.prestataire_id).exists():
            raise ValidationError({"prestataire": [PRESTATAIRE_FIXE]})

    def check_chevauchement(self) -> None:
        """Names the agreement in the way, and says what to do when it has no end (D9)."""
        if not (self.prestataire_id and self.date_debut):
            return
        autres = Convention.objects.filter(prestataire=self.prestataire_id).exclude(pk=self.pk)
        autres = autres.filter(Q(date_fin__isnull=True) | Q(date_fin__gte=self.date_debut))
        if self.date_fin:
            autres = autres.filter(date_debut__lte=self.date_fin)
        autre = autres.order_by("date_debut").first()
        if autre is None:
            return
        a_terminer = autre.date_fin is None and autre.date_debut < self.date_debut
        message = SANS_FIN if a_terminer else CHEVAUCHE
        raise ValidationError({"date_debut": [message.format(periode=autre.periode)]})
