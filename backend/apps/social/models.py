"""The module Social. See specs/2026-12-23-hospitals-providers and specs/2026-12-23-tariff-grid.

A provider (Prestataire) is one row for good, corrected in place: price lists, vouchers and
invoices will all point to it (D5). Its agreements (Convention) are dated records (D7), and so are
the versions of its price list (GrilleTarifaire), each with all its acts (Tarif).
"""

import re
import unicodedata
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
SANS_FIN = "La convention {periode} n'a pas de date de fin : donnez-lui-en une d'abord."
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


# The price lists (tariff grid).

GRILLE_EXISTE = "Ce prestataire a déjà une version à cette date."
GRILLE_FIGEE = "Cette version ne compte plus : elle ne se modifie pas."
GRILLE_PRESTATAIRE_FIXE = "Une grille ne peut pas passer à un autre prestataire."
TARIF_GRILLE_FIXE = "Un acte ne peut pas passer à une autre version."
ACTE_EXISTE = "Cet acte est déjà dans la grille."
ACTE_RENSEIGNE = "Le code et le libellé sont obligatoires."
PRIX_POSITIF = "Le prix doit être supérieur à zéro."
DEVISE_INCONNUE = "Devise inconnue : USD ou CDF."


class EtatGrille(models.TextChoices):
    EN_USAGE = "en_usage", "En usage"
    REMPLACEE = "remplacee", "Remplacée"
    ANNULEE = "annulee", "Annulée"


class OrigineGrille(models.TextChoices):
    IMPORT = "import", "Fichier Excel"
    COPIE = "copie", "Copie de la version précédente"
    VIDE = "vide", "Saisie"


class Devise(models.TextChoices):
    USD = "USD", "USD"
    CDF = "CDF", "CDF"


class GrilleTarifaire(NonSupprimable, BaseModel):
    """A version of a provider's whole price list, in force from date_effet until the provider's
    next version in use (tariff grid D1). Written by apps.social.tarifs; a replaced or cancelled
    one stays readable and no longer counts (D2, D3)."""

    module = "social"

    prestataire = models.ForeignKey(
        Prestataire, verbose_name="prestataire", on_delete=models.PROTECT, related_name="grilles"
    )
    date_effet = models.DateField("date d'effet")
    etat = models.CharField(
        "état", max_length=10, choices=EtatGrille.choices, default=EtatGrille.EN_USAGE
    )
    origine = models.CharField("origine", max_length=10, choices=OrigineGrille.choices)
    fichier_nom = models.CharField("fichier", max_length=255, blank=True)
    # For the audit log, which does not list the acts of an import (D19).
    nombre_initial = models.PositiveIntegerField("nombre d'actes à la création", default=0)

    class Meta:
        verbose_name = "grille tarifaire"
        verbose_name_plural = "grilles tarifaires"
        ordering = ["prestataire", "-date_effet", "-pk"]
        default_permissions = NO_DELETE
        constraints = [
            models.UniqueConstraint(
                fields=["prestataire", "date_effet"],
                condition=Q(etat="en_usage"),
                name="grille_une_version_par_date",
                violation_error_message=GRILLE_EXISTE,
            ),
            models.CheckConstraint(
                condition=Q(etat__in=EtatGrille.values), name="grille_etat_connu"
            ),
            models.CheckConstraint(
                condition=Q(origine__in=OrigineGrille.values), name="grille_origine_connue"
            ),
        ]

    def __str__(self):
        return f"Grille au {fr(self.date_effet)} — {self.prestataire}"

    @property
    def en_usage(self) -> bool:
        return self.etat == EtatGrille.EN_USAGE

    def clean(self):
        super().clean()
        if self.pk is not None:
            avant = type(self)._base_manager.get(pk=self.pk)
            if avant.prestataire_id != self.prestataire_id:
                raise ValidationError({"prestataire": [GRILLE_PRESTATAIRE_FIXE]})
            if not avant.en_usage:
                raise ValidationError(GRILLE_FIGEE)


class Tarif(NonSupprimable, BaseModel):
    """The price of an act in a version (tariff grid D6 to D11). `code` is the provider's own: it
    follows the act from one version to the next. Withdrawn by hand, it stays in the database."""

    module = "social"

    grille = models.ForeignKey(
        GrilleTarifaire, verbose_name="grille", on_delete=models.PROTECT, related_name="tarifs"
    )
    code = models.CharField("code", max_length=30)
    libelle = models.CharField("libellé", max_length=250)
    categorie = models.CharField("catégorie", max_length=100, blank=True)
    prix = models.DecimalField("prix unitaire", max_digits=12, decimal_places=2)
    devise = models.CharField("devise", max_length=3, choices=Devise.choices)
    retire = models.BooleanField("retiré", default=False, editable=False)

    class Meta:
        verbose_name = "tarif"
        verbose_name_plural = "tarifs"
        ordering = ["grille", "code"]
        default_permissions = NO_DELETE
        constraints = [
            models.UniqueConstraint(
                fields=["grille", "code"],
                condition=Q(retire=False),
                name="tarif_acte_unique",
                violation_error_message=ACTE_EXISTE,
            ),
            models.CheckConstraint(
                condition=Q(code__regex=r"\S") & Q(libelle__regex=r"\S") & Q(code=Upper("code")),
                name="tarif_renseigne",
                violation_error_message=ACTE_RENSEIGNE,
            ),
            models.CheckConstraint(
                condition=Q(prix__gt=0), name="tarif_prix_positif",
                violation_error_message=PRIX_POSITIF,
            ),
            models.CheckConstraint(
                condition=Q(devise__in=Devise.values), name="tarif_devise_connue",
                violation_error_message=DEVISE_INCONNUE,
            ),
        ]  # fmt: skip

    def __str__(self):
        return f"{self.code} — {self.libelle} ({self.grille})"

    def normalise(self) -> None:
        self.code = " ".join((self.code or "").split()).upper()
        for name in ("libelle", "categorie"):
            setattr(self, name, " ".join((getattr(self, name) or "").split()))

    def clean(self):
        super().clean()
        self.normalise()
        if self.pk is not None:
            avant = type(self)._base_manager.filter(pk=self.pk).values_list("grille_id", flat=True)
            if avant.first() != self.grille_id:
                raise ValidationError({"grille": [TARIF_GRILLE_FIXE]})
        if self.grille_id is None:
            return
        if not self.grille.en_usage:
            raise ValidationError(GRILLE_FIGEE)
        erreurs = {}
        if self.prix is not None and self.prix <= 0:
            erreurs["prix"] = [PRIX_POSITIF]
        autres = Tarif.objects.filter(grille=self.grille_id, retire=False).exclude(pk=self.pk)
        if self.code and autres.filter(code=self.code).exists():
            erreurs["code"] = [ACTE_EXISTE]
        if erreurs:
            raise ValidationError(erreurs)

    def save(self, **kwargs):
        self.normalise()
        if self.categorie:
            autres = Tarif.objects.filter(grille=self.grille_id, retire=False).exclude(pk=self.pk)
            connues = autres.order_by("pk").values_list("categorie", flat=True)
            self.categorie = Categories(connues).ecrire(self.categorie)
        super().save(**kwargs)


class Categories:
    """One spelling per category of a version: the first one met (tariff grid D10)."""

    def __init__(self, connues=()):
        self.par_cle: dict[str, str] = {}
        for categorie in connues:
            self.ecrire(categorie)

    def ecrire(self, categorie: str) -> str:
        texte = unicodedata.normalize("NFD", categorie.casefold())
        cle = "".join(c for c in texte if not unicodedata.combining(c))
        return self.par_cle.setdefault(cle, categorie)
