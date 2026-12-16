"""Pay items: what a payslip can hold and how SyRH computes each line (pay items D1 to D8,
specs/2026-12-14-pay-items). The scales of phase 6.2 give the amounts and rates; the phases 6.4
to 6.10 compute the items."""

from decimal import ROUND_HALF_UP, Decimal

from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import RangeOperators
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Case, F, Q, Value, When

from apps.core.models import NO_DELETE, BaseModel
from apps.referentiels.models import (
    ClassificationQuerySet,
    DateRange,
    FlatListRules,
    RegleFixeMixin,
    closing_after_opening,
    unique_per_period,
)
from apps.validations.models import StatutOperation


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
    TRANSPORT = "transport", "Transport"
    LOGEMENT = "logement", "Logement"
    ANCIENNETE = "anciennete", "Prime d'ancienneté"
    ALLOCATIONS_FAMILIALES = "allocations_familiales", "Allocations familiales"
    PRIME_SCOLARITE = "prime_scolarite", "Prime de scolarité"
    INTERIM = "interim", "Prime d'intérim"
    HEURES_SUP = "heures_sup", "Heures supplémentaires"
    ABSENCE = "absence", "Retenue pour absence"
    DECISION = "decision", "Retenue sur décision"  # variable items D19
    CNSS = "cnss", "CNSS"
    IPR = "ipr", "IPR"
    PRET = "pret", "Remboursement de prêt"
    PRET_BANCAIRE = "pret_bancaire", "Retenue pour prêt bancaire"


class GenreBareme(models.TextChoices):
    """The kind of values an item's scale holds (pay scales D2)."""

    PAR_GRADE = "par_grade", "Montant par grade"
    TAUX = "taux", "Taux"
    TRANCHES_IPR = "tranches_ipr", "Tranches de l'IPR"
    ALLOCATIONS = "allocations", "Montants par enfant et pour l'épouse"


# The roles computed from an amount per grade, a rate, brackets or two amounts (pay scales D2).
GENRE_PAR_ROLE = {
    RoleRubrique.SALAIRE_BASE: GenreBareme.PAR_GRADE,
    RoleRubrique.TRANSPORT: GenreBareme.PAR_GRADE,
    RoleRubrique.LOGEMENT: GenreBareme.PAR_GRADE,
    RoleRubrique.ANCIENNETE: GenreBareme.PAR_GRADE,
    RoleRubrique.INTERIM: GenreBareme.PAR_GRADE,
    RoleRubrique.PRIME_SCOLARITE: GenreBareme.PAR_GRADE,
    RoleRubrique.CNSS: GenreBareme.TAUX,
    RoleRubrique.IPR: GenreBareme.TRANCHES_IPR,
    RoleRubrique.ALLOCATIONS_FAMILIALES: GenreBareme.ALLOCATIONS,
}

BASE_REQUISE = "Choisissez la base à laquelle s'applique le taux."
BASE_INUTILE = "Une base ne sert qu'au mode « Taux × base »."
ROLE_REQUIS = "Choisissez ce que SyRH calcule pour cette rubrique."
ROLE_INUTILE = "Un rôle ne sert qu'au mode « Calculé par SyRH »."
ROLE_PRIS = "Une autre rubrique tient déjà ce rôle sur une partie de cette période."
ORDRE_MIN = "L'ordre commence à 1."
RUBRIQUE_SAISIE = (
    "Cette rubrique a déjà des saisies du mois : {regle} ne peut plus changer. Fermez-la et "
    "ouvrez-en une autre."
)


class RubriquePaie(RegleFixeMixin, FlatListRules, BaseModel):
    """An item of the payslip, such as Cotisation syndicale (pay items D1 to D8).

    Nature, mode, role and base are the rules a payroll follows: once the item has an entry of
    a month (typed items D20) or a payroll uses it (phase 6.10 adds the relation), they change
    only through a successor (D8).
    Labels, flags and order are corrected in place.
    """

    module = "paie"

    REGLES_FIXES = {
        "nature": "sa nature",
        "mode_calcul": "son mode de calcul",
        "role": "son rôle",
        "base": "sa base",
    }
    RELATION = "saisies"  # and the payroll lines of phase 6.10
    MESSAGE = RUBRIQUE_SAISIE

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
        "imposable",
        default=False,
        help_text="Sans effet sur une rubrique ajoutée : l'IPR porte sur le seul salaire de base.",
    )
    cotisable = models.BooleanField(
        "cotisable",
        default=False,
        help_text="Sans effet sur une rubrique ajoutée : la CNSS porte sur le seul salaire de "
        "base.",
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

    def ouverte_le(self, jour) -> bool:
        return self.date_ouverture <= jour and (
            self.date_fermeture is None or jour < self.date_fermeture
        )

    @property
    def genre_bareme(self) -> str:
        """The kind of scale the item takes, or "" when it takes none (pay scales D2)."""
        if self.mode_calcul == ModeCalcul.BAREME_GRADE:
            return GenreBareme.PAR_GRADE
        if self.mode_calcul == ModeCalcul.TAUX_BASE:
            return GenreBareme.TAUX
        return GENRE_PAR_ROLE.get(self.role, "")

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


# Pay scales: dated versions of an item's values (pay scales D1 to D8).

MONTANT = {"max_digits": 10, "decimal_places": 2}
TAUX = {"max_digits": 5, "decimal_places": 2}
MONTANT_NEGATIF = "Un montant ne peut pas être négatif."
TAUX_HORS_BORNES = "Un taux va de 0 à 100 %."
VERSION_EXISTE = "Cette rubrique a déjà une version de barème à cette date."


class Bareme(BaseModel):
    """A version of one pay item's values, in force from date_effet until the item's next version
    (pay scales D1). It holds a rate, two family amounts, or lines: amounts per grade
    (MontantGrade) or IPR brackets (TrancheIPR). Saved with its lines through
    apps.paie.baremes, never deleted."""

    module = "paie"

    rubrique = models.ForeignKey(
        RubriquePaie, verbose_name="rubrique", on_delete=models.PROTECT, related_name="baremes"
    )
    date_effet = models.DateField("date d'effet")
    taux = models.DecimalField("taux (%)", null=True, blank=True, **TAUX)
    montant_enfant = models.DecimalField(
        "montant par enfant (USD)", null=True, blank=True, **MONTANT
    )
    montant_epouse = models.DecimalField(
        "montant pour l'épouse (USD)", null=True, blank=True, **MONTANT
    )

    class Meta:
        verbose_name = "barème de paie"
        verbose_name_plural = "barèmes de paie"
        ordering = ["rubrique__code", "-date_effet"]
        default_permissions = NO_DELETE
        constraints = [
            models.UniqueConstraint(
                fields=["rubrique", "date_effet"],
                name="bareme_une_version_par_date",
                violation_error_message=VERSION_EXISTE,
            ),
            models.CheckConstraint(
                condition=Q(taux__isnull=True) | Q(taux__gte=0, taux__lte=100),
                name="bareme_taux_borne",
                violation_error_message=TAUX_HORS_BORNES,
            ),
            models.CheckConstraint(
                condition=(Q(montant_enfant__isnull=True) | Q(montant_enfant__gte=0))
                & (Q(montant_epouse__isnull=True) | Q(montant_epouse__gte=0)),
                name="bareme_montants_positifs",
                violation_error_message=MONTANT_NEGATIF,
            ),
        ]

    def __str__(self):
        return f"{self.rubrique.code} au {self.date_effet:%d/%m/%Y}"


class MontantGrade(BaseModel):
    """The amount of one grade in a version (pay scales D4), in USD."""

    module = "paie"

    bareme = models.ForeignKey(
        Bareme, verbose_name="barème", on_delete=models.CASCADE, related_name="montants"
    )
    grade = models.ForeignKey(
        "referentiels.Grade", verbose_name="grade", on_delete=models.PROTECT, related_name="+"
    )
    montant = models.DecimalField("montant (USD)", **MONTANT)

    class Meta:
        verbose_name = "montant par grade"
        verbose_name_plural = "montants par grade"
        ordering = ["bareme", "grade__categorie__rang", "grade__rang"]
        default_permissions = NO_DELETE
        constraints = [
            models.UniqueConstraint(fields=["bareme", "grade"], name="montantgrade_unique"),
            models.CheckConstraint(
                condition=Q(montant__gte=0),
                name="montantgrade_positif",
                violation_error_message=MONTANT_NEGATIF,
            ),
        ]

    def __str__(self):
        return f"{self.bareme} — {self.grade.code} : {self.montant} USD"


class TrancheIPR(BaseModel):
    """An IPR bracket of a version (pay scales D6): the base salary up to plafond, or above the
    previous bracket when plafond is empty, is taxed at taux on the whole of it."""

    module = "paie"

    bareme = models.ForeignKey(
        Bareme, verbose_name="barème", on_delete=models.CASCADE, related_name="tranches"
    )
    plafond = models.DecimalField("plafond (USD)", null=True, blank=True, **MONTANT)
    taux = models.DecimalField("taux (%)", **TAUX)

    class Meta:
        verbose_name = "tranche de l'IPR"
        verbose_name_plural = "tranches de l'IPR"
        ordering = ["bareme", F("plafond").asc(nulls_last=True)]
        default_permissions = NO_DELETE
        constraints = [
            models.UniqueConstraint(
                fields=["bareme", "plafond"], name="trancheipr_unique", nulls_distinct=False
            ),
            models.CheckConstraint(
                condition=Q(taux__gte=0, taux__lte=100),
                name="trancheipr_taux_borne",
                violation_error_message=TAUX_HORS_BORNES,
            ),
            models.CheckConstraint(
                condition=Q(plafond__isnull=True) | Q(plafond__gt=0),
                name="trancheipr_plafond_positif",
            ),
        ]

    def __str__(self):
        jusqu = f"jusqu'à {self.plafond} USD" if self.plafond is not None else "au-delà"
        return f"{self.bareme} — {jusqu} : {self.taux} %"


class EtatPeriode(models.TextChoices):
    """The states of a month of pay (pay period D2)."""

    OUVERTE = "ouverte", "Ouverte"
    EN_COURS = "en_cours", "En cours"
    CLOTUREE = "cloturee", "Clôturée"


PERIODE_PREMIER_JOUR = "Une période de paie porte sur un mois : indiquez son premier jour."
PERIODE_EXISTE = "Ce mois de paie est déjà ouvert."
PERIODE_CLOTUREE = "Ce mois de paie est clôturé : il ne peut plus être modifié."
PERIODE_JAMAIS_SUPPRIMEE = "Une période de paie n'est jamais supprimée."
PERIODE_FIGEE = "Seul le démarrage du traitement modifie une période de paie."
SCOLARITE_EN_DOUBLE = "La prime de scolarité est déjà versée cette année-là."
SCOLARITE_FIGEE = "Le mois de la prime de scolarité se choisit ou se retire, il ne se modifie pas."
CLOTURE_FIGEE = "Une demande de clôture ne se modifie pas et n'est jamais supprimée."
CLOTURE_EN_DOUBLE = "Ce mois a déjà une demande de clôture."


class PeriodePaie(BaseModel):
    """One month of pay (pay period D1 to D4, specs/2026-12-15-pay-period). Only the start of the
    work is stored: whether the month is closed is read from its closing's operation."""

    module = "paie"

    mois = models.DateField(
        "mois",
        unique=True,
        help_text="Premier jour du mois.",
        error_messages={"unique": PERIODE_EXISTE},
    )
    demarree_le = models.DateTimeField("traitement démarré le", null=True, blank=True)

    class Meta:
        verbose_name = "période de paie"
        verbose_name_plural = "périodes de paie"
        ordering = ["-mois"]
        default_permissions = NO_DELETE
        permissions = [
            ("soumettre_cloture", "Peut soumettre la clôture de la paie"),
            ("view_calcul", "Peut voir le calcul de la paie du mois"),  # base salary D14
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(mois__day=1),
                name="periodepaie_premier_jour",
                violation_error_message=PERIODE_PREMIER_JOUR,
            ),
        ]

    def __str__(self):
        return f"Paie {self.mois:%m/%Y}"

    @property
    def cloture(self) -> "CloturePaie | None":
        """The month's current closing request, rejected or not."""
        return next((c for c in self.clotures.all() if not c.remplace), None)

    @property
    def etat(self) -> str:
        cloture = self.cloture
        if cloture is not None and cloture.operation.statut == StatutOperation.VALIDEE:
            return EtatPeriode.CLOTUREE
        return EtatPeriode.EN_COURS if self.demarree_le else EtatPeriode.OUVERTE

    def save(self, **kwargs):
        if not self._state.adding:
            # Read again: this object may be older than the closing (D8).
            actuelle = type(self).objects.get(pk=self.pk)
            if actuelle.etat == EtatPeriode.CLOTUREE:
                raise PermissionError(PERIODE_CLOTUREE)
            if actuelle.mois != self.mois or actuelle.demarree_le is not None:
                raise PermissionError(PERIODE_FIGEE)
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(PERIODE_JAMAIS_SUPPRIMEE)


class CloturePaie(BaseModel):
    """One submission of a month's closing to the circuit (D5, D6). A rejected one is kept and
    marked `remplace` when the month is submitted again."""

    module = "paie"

    periode = models.ForeignKey(
        PeriodePaie, verbose_name="période", on_delete=models.PROTECT, related_name="clotures"
    )
    operation = models.OneToOneField(
        "validations.Operation",
        verbose_name="opération",
        on_delete=models.PROTECT,
        related_name="cloture_paie",
    )
    remplace = models.BooleanField("remplacée", default=False, editable=False)

    class Meta:
        verbose_name = "clôture de la paie"
        verbose_name_plural = "clôtures de la paie"
        ordering = ["-pk"]
        default_permissions = ("view",)
        constraints = [
            models.UniqueConstraint(
                fields=["periode"],
                condition=Q(remplace=False),
                name="cloturepaie_une_par_periode",
                violation_error_message=CLOTURE_EN_DOUBLE,
            ),
        ]

    def __str__(self):
        return f"Clôture de la paie {self.periode.mois:%m/%Y}"

    def save(self, **kwargs):
        if not self._state.adding and set(kwargs.get("update_fields") or ()) != {"remplace"}:
            raise PermissionError(CLOTURE_FIGEE)
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(CLOTURE_FIGEE)


class VersementScolarite(BaseModel):
    """The month of pay that carries the school bonus, one per calendar year (family D6, D9,
    specs/2026-12-15-family-allowances). Set and taken off through apps.paie.periodes."""

    module = "paie"

    periode = models.OneToOneField(
        PeriodePaie, verbose_name="période", on_delete=models.PROTECT, related_name="scolarite"
    )
    annee = models.PositiveSmallIntegerField(
        "année", unique=True, editable=False, error_messages={"unique": SCOLARITE_EN_DOUBLE}
    )

    class Meta:
        verbose_name = "versement de la prime de scolarité"
        verbose_name_plural = "versements de la prime de scolarité"
        ordering = ["-annee"]
        default_permissions = ("view",)

    def __str__(self):
        return f"Prime de scolarité {self.annee}, paie {self.periode.mois:%m/%Y}"

    def _verifier_ouvert(self) -> None:
        if PeriodePaie.objects.get(pk=self.periode_id).etat == EtatPeriode.CLOTUREE:
            raise PermissionError(PERIODE_CLOTUREE)

    def save(self, **kwargs):
        if not self._state.adding:
            raise PermissionError(SCOLARITE_FIGEE)
        self._verifier_ouvert()
        self.annee = self.periode.mois.year
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        self._verifier_ouvert()
        return super().delete(*args, **kwargs)


# What Rémunération types for one month (typed items, specs/2026-12-15-typed-items).

MODES_SAISIS = (ModeCalcul.MONTANT_SAISI, ModeCalcul.QUANTITE_TAUX)
SAISIE_EN_DOUBLE = "Cet agent a déjà une saisie de cette rubrique pour ce mois : corrigez-la."
SAISIE_POSITIVE = "Indiquez un nombre supérieur à zéro."
SAISIE_SELON_MODE = "Saisissez un montant, ou une quantité et un taux, selon la rubrique."
SAISIE_FIGEE = "Seuls les valeurs et le motif d'une saisie se corrigent."
SAISIE_MOTIF = "Indiquez le motif, en 3 caractères au moins."


class SaisiePaie(BaseModel):
    """An amount, or a quantity and its unit rate, typed for an agent and a month (D12, D13).
    Written through apps.paie.saisies, which holds the month's lock (D16)."""

    module = "paie"

    periode = models.ForeignKey(
        PeriodePaie, verbose_name="période", on_delete=models.PROTECT, related_name="saisies"
    )
    agent = models.ForeignKey(
        "agents.Agent", verbose_name="agent", on_delete=models.PROTECT, related_name="saisies_paie"
    )
    rubrique = models.ForeignKey(
        RubriquePaie, verbose_name="rubrique", on_delete=models.PROTECT, related_name="saisies"
    )
    montant = models.DecimalField("montant (USD)", null=True, blank=True, **MONTANT)
    quantite = models.DecimalField(
        "quantité", null=True, blank=True, max_digits=7, decimal_places=2
    )
    taux_unitaire = models.DecimalField("taux unitaire (USD)", null=True, blank=True, **MONTANT)
    motif = models.CharField("motif", max_length=255)

    class Meta:
        verbose_name = "saisie de paie"
        verbose_name_plural = "saisies de paie"
        ordering = ["-periode__mois", "rubrique__ordre", "rubrique__code", "agent__nom", "pk"]
        default_permissions = ("view",)
        permissions = [("saisir_elements", "Peut saisir les éléments de paie du mois")]  # D29
        constraints = [
            models.UniqueConstraint(
                fields=["periode", "agent", "rubrique"],
                name="saisiepaie_une_par_agent_rubrique_mois",
                violation_error_message=SAISIE_EN_DOUBLE,
            ),
            models.CheckConstraint(
                condition=Q(
                    montant__isnull=False, quantite__isnull=True, taux_unitaire__isnull=True
                )
                | Q(montant__isnull=True, quantite__isnull=False, taux_unitaire__isnull=False),
                name="saisiepaie_montant_ou_quantite",
                violation_error_message=SAISIE_SELON_MODE,
            ),
            models.CheckConstraint(
                condition=(Q(montant__isnull=True) | Q(montant__gt=0))
                & (Q(quantite__isnull=True) | Q(quantite__gt=0))
                & (Q(taux_unitaire__isnull=True) | Q(taux_unitaire__gt=0)),
                name="saisiepaie_valeurs_positives",
                violation_error_message=SAISIE_POSITIVE,
            ),
        ]

    def __str__(self):
        return f"{self.rubrique.code}, {self.agent.matricule}, paie {self.periode.mois:%m/%Y}"

    @property
    def total(self) -> Decimal:
        """What the entry pays or withholds, rounded once (D14)."""
        if self.montant is not None:
            return self.montant
        return (self.quantite * self.taux_unitaire).quantize(Decimal("0.01"), ROUND_HALF_UP)

    def _verifier_ouvert(self) -> None:
        if PeriodePaie.objects.get(pk=self.periode_id).etat == EtatPeriode.CLOTUREE:
            raise PermissionError(PERIODE_CLOTUREE)

    def save(self, **kwargs):
        self._verifier_ouvert()
        if not self._state.adding:
            avant = type(self).objects.get(pk=self.pk)
            if any(
                getattr(avant, champ) != getattr(self, champ)
                for champ in ("periode_id", "agent_id", "rubrique_id")
            ):
                raise PermissionError(SAISIE_FIGEE)
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        self._verifier_ouvert()
        return super().delete(*args, **kwargs)
