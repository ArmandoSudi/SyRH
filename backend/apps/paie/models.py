"""Pay items: what a payslip can hold and how SyRH computes each line (pay items D1 to D8,
specs/2026-12-14-pay-items). The scales of phase 6.2 give the amounts and rates; the phases 6.4
to 6.10 compute the items."""

from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import RangeOperators
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Case, Q, Value, When

from apps.core.models import NO_DELETE, BaseModel
from apps.referentiels.models import (
    ClassificationQuerySet,
    DateRange,
    FlatListRules,
    RegleFixeMixin,
    closing_after_opening,
    unique_per_period,
)


class NatureRubrique(models.TextChoices):
    """Where an item sits on the payslip (D3)."""

    GAIN = "gain", "Gain"
    RETENUE = "retenue", "Retenue"
    AVANTAGE_LEGAL = "avantage_legal", "Avantage légal"
    COTISATION_PATRONALE = "cotisation_patronale", "Cotisation patronale"


# The natures in their payslip order: gains, deductions, statutory benefits, then what ARPTC
# pays on top (D3, D7; cahier des charges 7.6).
RANG_NATURE = Case(
    *(When(nature=nature, then=Value(rang)) for rang, nature in enumerate(NatureRubrique.values)),
)


class ModeCalcul(models.TextChoices):
    """How SyRH computes an item (D4)."""

    BAREME_GRADE = "bareme_grade", "Barème par grade"
    TAUX_BASE = "taux_base", "Taux × base"
    QUANTITE_TAUX = "quantite_taux", "Quantité × taux"
    MONTANT_SAISI = "montant_saisi", "Montant saisi"
    CALCULE = "calcule", "Calculé par SyRH"


class BaseCalcul(models.TextChoices):
    """What a « Taux × base » item applies its rate to (D4)."""

    SALAIRE_BASE = "salaire_base", "Salaire de base"
    BRUT = "brut", "Total brut"


class RoleRubrique(models.TextChoices):
    """The items the pay engine computes itself and finds by role, never by code (D5)."""

    SALAIRE_BASE = "salaire_base", "Salaire de base"
    ANCIENNETE = "anciennete", "Prime d'ancienneté"
    ALLOCATIONS_FAMILIALES = "allocations_familiales", "Allocations familiales"
    PRIME_SCOLARITE = "prime_scolarite", "Prime de scolarité"
    INTERIM = "interim", "Prime d'intérim"
    HEURES_SUP = "heures_sup", "Heures supplémentaires"
    ABSENCE = "absence", "Retenue pour absence"
    CNSS = "cnss", "CNSS"
    IPR = "ipr", "IPR"
    PRET = "pret", "Remboursement de prêt"
    PRET_BANCAIRE = "pret_bancaire", "Retenue pour prêt bancaire"


BASE_REQUISE = "Choisissez la base à laquelle s'applique le taux."
BASE_INUTILE = "Une base ne sert qu'au mode « Taux × base »."
ROLE_REQUIS = "Choisissez ce que SyRH calcule pour cette rubrique."
ROLE_INUTILE = "Un rôle ne sert qu'au mode « Calculé par SyRH »."
ROLE_PRIS = "Une autre rubrique tient déjà ce rôle sur une partie de cette période."
ORDRE_MIN = "L'ordre commence à 1."


class RubriquePaie(RegleFixeMixin, FlatListRules, BaseModel):
    """An item of the payslip, such as Cotisation syndicale (pay items D1 to D8).

    Nature, mode, role and base are the rules a payroll follows: once a payroll uses the
    item (phase 6.10 adds the relation), they change only through a successor (D8).
    Labels, flags and order are corrected in place.
    """

    module = "paie"

    REGLES_FIXES = {
        "nature": "sa nature",
        "mode_calcul": "son mode de calcul",
        "role": "son rôle",
        "base": "sa base",
    }
    OBJETS = "paies"
    RELATION = ""  # the payroll lines of phase 6.10

    code = models.CharField("code", max_length=20)
    libelle = models.CharField("libellé", max_length=150)
    libelle_en = models.CharField(
        "libellé anglais", max_length=150, help_text="Pour le bulletin bilingue."
    )
    nature = models.CharField("nature", max_length=30, choices=NatureRubrique.choices)
    mode_calcul = models.CharField("mode de calcul", max_length=20, choices=ModeCalcul.choices)
    role = models.CharField(
        "rôle",
        max_length=30,
        choices=RoleRubrique.choices,
        blank=True,
        help_text="Ce que SyRH calcule, pour le mode « Calculé par SyRH ».",
    )
    base = models.CharField(
        "base",
        max_length=20,
        choices=BaseCalcul.choices,
        blank=True,
        help_text="Ce à quoi s'applique le taux, pour le mode « Taux × base ».",
    )
    imposable = models.BooleanField(
        "imposable", default=False, help_text="Compté dans la base de l'IPR."
    )
    cotisable = models.BooleanField(
        "cotisable", default=False, help_text="Compté dans la base de la CNSS."
    )
    ordre = models.PositiveSmallIntegerField(
        "ordre",
        validators=[MinValueValidator(1, ORDRE_MIN)],
        help_text="Place sur le bulletin, parmi les rubriques de même nature.",
    )
    date_ouverture = models.DateField("date d'ouverture")
    date_fermeture = models.DateField(
        "date de fermeture",
        null=True,
        blank=True,
        help_text="Premier jour où la rubrique n'existe plus.",
    )

    objects = ClassificationQuerySet.as_manager()

    class Meta:
        verbose_name = "rubrique de paie"
        verbose_name_plural = "rubriques de paie"
        ordering = [RANG_NATURE, "ordre", "code", "date_ouverture"]
        default_permissions = NO_DELETE
        constraints = [
            closing_after_opening("rubriquepaie_fermeture_apres_ouverture"),
            unique_per_period(
                "rubriquepaie_code_unique_par_periode",
                "code",
                message="Une autre rubrique porte déjà ce code sur une partie de cette période.",
            ),
            ExclusionConstraint(
                name="rubriquepaie_role_unique_par_periode",
                expressions=[
                    ("role", RangeOperators.EQUAL),
                    (
                        DateRange("date_ouverture", "date_fermeture", Value("[)")),
                        RangeOperators.OVERLAPS,
                    ),
                ],
                condition=~Q(role=""),
                violation_error_message=ROLE_PRIS,
            ),
            models.CheckConstraint(
                condition=(Q(mode_calcul=ModeCalcul.TAUX_BASE) & ~Q(base=""))
                | (~Q(mode_calcul=ModeCalcul.TAUX_BASE) & Q(base="")),
                name="rubriquepaie_base_selon_mode",
                violation_error_message=BASE_REQUISE,
            ),
            models.CheckConstraint(
                condition=(Q(mode_calcul=ModeCalcul.CALCULE) & ~Q(role=""))
                | (~Q(mode_calcul=ModeCalcul.CALCULE) & Q(role="")),
                name="rubriquepaie_role_selon_mode",
                violation_error_message=ROLE_REQUIS,
            ),
            models.CheckConstraint(
                condition=Q(ordre__gte=1),
                name="rubriquepaie_ordre_positif",
                violation_error_message=ORDRE_MIN,
            ),
        ]

    def __str__(self):
        return f"{self.code} — {self.libelle}"

    def clean(self):
        errors: dict[str, list[str]] = {}
        taux = self.mode_calcul == ModeCalcul.TAUX_BASE
        calcule = self.mode_calcul == ModeCalcul.CALCULE
        if self.mode_calcul and taux and not self.base:
            errors["base"] = [BASE_REQUISE]
        if self.mode_calcul and not taux and self.base:
            errors["base"] = [BASE_INUTILE]
        if self.mode_calcul and calcule and not self.role:
            errors["role"] = [ROLE_REQUIS]
        if self.mode_calcul and not calcule and self.role:
            errors["role"] = [ROLE_INUTILE]
        if errors:
            raise ValidationError(errors)
        super().clean()

    def validate_constraints(self, exclude=None):
        """Report a role already held on its field, not at the top of the form."""
        try:
            super().validate_constraints(exclude=exclude)
        except ValidationError as error:
            messages = error.message_dict if hasattr(error, "error_dict") else {}
            if ROLE_PRIS in messages.get("__all__", []):
                messages["__all__"].remove(ROLE_PRIS)
                if not messages["__all__"]:
                    del messages["__all__"]
                messages.setdefault("role", []).append(ROLE_PRIS)
                raise ValidationError(messages) from error
            raise
