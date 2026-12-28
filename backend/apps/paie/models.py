"""Pay items: what a payslip can hold and how SyRH computes each line (pay items D1 to D8,
specs/2026-12-14-pay-items). The scales of phase 6.2 give the amounts and rates; the phases 6.4
to 6.10 compute the items."""

import uuid
from decimal import ROUND_HALF_UP, ROUND_UP, Decimal

from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import RangeOperators
from django.core.exceptions import ValidationError
from django.core.serializers.json import DjangoJSONEncoder
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Case, F, Q, Value, When
from django.utils import timezone

from apps.core.models import NO_DELETE, BaseModel, BaseQuerySet
from apps.core.storage import get_document_storage
from apps.referentiels.models import (
    ClassificationQuerySet,
    DateRange,
    FlatListRules,
    RegleFixeMixin,
    closing_after_opening,
    unique_per_period,
)
from apps.validations.models import EN_COURS, MODIFIABLES, StatutOperation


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
    TROP_PERCU = "trop_percu", "Trop-perçu"  # retroactive adjustments D11
    AVANCE = "avance", "Remboursement d'avance"  # advances and loans D2
    CONGE = "conge", "Indemnité de congé non pris"  # final settlement D9


class Organisme(models.TextChoices):
    """The body an item is declared to (registers and returns D8)."""

    CNSS = "cnss", "CNSS"
    DGI = "dgi", "DGI"
    INPP = "inpp", "INPP"
    ONEM = "onem", "ONEM"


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
ORGANISME_INUTILE = "Seules une retenue et une cotisation patronale se déclarent à un organisme."
RUBRIQUE_SAISIE = (
    "Cette rubrique a déjà des saisies du mois : {regle} ne peut plus changer. Fermez-la et "
    "ouvrez-en une autre."
)
RUBRIQUE_PAYEE = (
    "Une paie enregistrée utilise cette rubrique : {regle} ne peut plus changer. Fermez-la et "
    "ouvrez-en une autre."
)

RUBRIQUE_DECOMPTE = (
    "Un décompte final utilise cette rubrique : {regle} ne peut plus changer. Fermez-la et "
    "ouvrez-en une autre."
)


class RubriquePaie(RegleFixeMixin, FlatListRules, BaseModel):
    """An item of the payslip, such as Cotisation syndicale (pay items D1 to D8).

    Nature, mode, role and base are the rules a payroll follows: once the item has an entry of
    a month (typed items D20) or a month in the circuit or closed holds it (payroll run D13),
    they change only through a successor (D8).
    Labels, flags and order are corrected in place.
    """

    module = "paie"

    REGLES_FIXES = {
        "nature": "sa nature",
        "mode_calcul": "son mode de calcul",
        "role": "son rôle",
        "base": "sa base",
    }
    RELATION = "saisies"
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
    # Changes no pay, so it can be corrected at any time (registers and returns D8).
    organisme = models.CharField(
        "organisme",
        max_length=10,
        choices=Organisme.choices,
        blank=True,
        help_text="À qui la retenue ou la cotisation patronale est déclarée.",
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
                condition=Q(organisme="")
                | Q(nature__in=[NatureRubrique.RETENUE, NatureRubrique.COTISATION_PATRONALE]),
                name="rubriquepaie_organisme_selon_nature",
                violation_error_message=ORGANISME_INUTILE,
            ),
            models.CheckConstraint(
                condition=Q(ordre__gte=1),
                name="rubriquepaie_ordre_positif",
                violation_error_message=ORDRE_MIN,
            ),
        ]

    def __str__(self):
        return f"{self.code} — {self.libelle}"

    def message_regle(self) -> str:
        if message := super().message_regle():
            return message
        payee = LigneBulletin.objects.filter(
            CHIFFRES_RETENUS, rubrique=self, bulletin__cloture__remplace=False
        )
        if payee.exists():
            return RUBRIQUE_PAYEE
        prevue = LigneDecompte.objects.filter(
            rubrique=self, decompte__retire=False, decompte__operation__statut__in=STATUTS_RETENUS
        )
        return RUBRIQUE_DECOMPTE if prevue.exists() else ""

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
        declarables = ("", NatureRubrique.RETENUE, NatureRubrique.COTISATION_PATRONALE)
        if self.organisme and self.nature not in declarables:
            errors["organisme"] = [ORGANISME_INUTILE]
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
BULLETIN_FIGE = "Un bulletin enregistré ne se modifie pas et n'est jamais supprimé."
BULLETIN_FAUX = "Le net à payer n'est pas le total brut + les avantages − les retenues."

# The figures that count are those of a month in the circuit or closed (payroll run D4, D12).
STATUTS_RETENUS = (*EN_COURS, StatutOperation.VALIDEE)
CHIFFRES_RETENUS = Q(bulletin__cloture__operation__statut__in=STATUTS_RETENUS)
TOTAL = {"max_digits": 14, "decimal_places": 2}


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
            # Payslips by email D6, D15.
            ("envoyer_bulletins", "Peut envoyer les bulletins par courriel"),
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


class CloturePaieManager(models.Manager.from_queryset(BaseQuerySet)):
    """Without the control report, which is as long as the month has agents: read when asked."""

    def get_queryset(self):
        return super().get_queryset().defer("controle")


class CloturePaie(BaseModel):
    """One submission of a month's closing to the circuit (D5, D6). A rejected one is kept and
    marked `remplace` when the month is submitted again.

    It carries the month's figures, saved with it (payroll run D1, D9, D11): the four totals, and
    the answer of « Calcul » without its agents. They are None for a month closed before phase
    6.10. The agents' are in BulletinPaie."""

    module = "paie"
    HORS_AUDIT = ("calcul", "controle")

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
    nombre_agents = models.PositiveIntegerField("agents payés", null=True, editable=False)
    total_brut = models.DecimalField("total brut (USD)", null=True, editable=False, **TOTAL)
    total_retenues = models.DecimalField(
        "total des retenues (USD)", null=True, editable=False, **TOTAL
    )
    net = models.DecimalField("net à payer (USD)", null=True, editable=False, **TOTAL)
    # The days the monthly amounts are divided by, for the daily rates of the payslip (payslip D7).
    jours_mois = models.PositiveSmallIntegerField(
        "jours de paie d'un mois complet", null=True, editable=False
    )
    calcul = models.JSONField(
        "calcul du mois", null=True, editable=False, encoder=DjangoJSONEncoder
    )
    # Read before the calculation: what changed since may need an adjustment (retroactive
    # adjustments D20). None for a month submitted before phase 6.14.
    calcule_le = models.DateTimeField("calculée le", null=True, editable=False)
    # The control report as submitted, its justifications included (control report D15). None when
    # the month had nothing to be compared with, or was submitted before phase 6.12.
    controle = models.JSONField(
        "état de contrôle", null=True, editable=False, encoder=DjangoJSONEncoder
    )

    objects = CloturePaieManager()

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

    @property
    def fait_foi(self) -> bool:
        """Whether these are the month's figures: saved, and not rejected (payroll run D4)."""
        return self.calcul is not None and self.operation.statut in STATUTS_RETENUS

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


class BulletinFige(BaseModel):
    """Written once, in bulk, with the closing that audits it (payroll run D10, D11)."""

    module = "paie"

    class Meta:
        abstract = True

    def save(self, **kwargs):
        raise PermissionError(BULLETIN_FIGE)

    def delete(self, *args, **kwargs):
        raise PermissionError(BULLETIN_FIGE)


class BulletinPaie(BulletinFige):
    """What the month pays an agent, as submitted (payroll run D6 to D9): who they were then, the
    totals, and the detail of « Calcul », which serves the display only."""

    cloture = models.ForeignKey(
        CloturePaie, verbose_name="clôture", on_delete=models.PROTECT, related_name="bulletins"
    )
    agent = models.ForeignKey(
        "agents.Agent", verbose_name="agent", on_delete=models.PROTECT, related_name="bulletins"
    )
    matricule = models.CharField("matricule", max_length=20)
    nom = models.CharField("nom", max_length=310)
    numero_cnss = models.CharField("numéro CNSS", max_length=40, blank=True)
    date_engagement = models.DateField("date d'engagement", null=True)
    annees = models.PositiveSmallIntegerField("années d'ancienneté")
    # On the last day in service of the month.
    grade = models.ForeignKey(
        "referentiels.Grade", verbose_name="grade", on_delete=models.PROTECT, related_name="+"
    )
    grade_code = models.CharField("code du grade", max_length=20)
    grade_nom = models.CharField("nom du grade", max_length=150)
    echelon = models.PositiveSmallIntegerField("échelon")
    fonction = models.CharField("fonction", max_length=150, blank=True)
    unite = models.ForeignKey(
        "referentiels.UniteOrganisationnelle",
        verbose_name="unité",
        on_delete=models.PROTECT,
        null=True,
        related_name="+",
    )
    unite_nom = models.CharField("nom de l'unité", max_length=200, blank=True)
    epouse = models.BooleanField("épouse à charge")
    enfants = models.PositiveSmallIntegerField("enfants à charge")

    jours_dus = models.PositiveSmallIntegerField("jours dus")
    base_cotisations = models.DecimalField("base des cotisations (USD)", **MONTANT)
    total_brut = models.DecimalField("total brut (USD)", **MONTANT)
    avantages = models.DecimalField("avantages légaux (USD)", **MONTANT)
    total_retenues = models.DecimalField("total des retenues (USD)", **MONTANT)
    net = models.DecimalField("net à payer (USD)", **MONTANT)
    detail = models.JSONField("détail du calcul", encoder=DjangoJSONEncoder)
    # The final settlement it pays (final settlement D7).
    decompte = models.ForeignKey(
        "paie.DecompteFinal", verbose_name="décompte final", on_delete=models.PROTECT, null=True,
        related_name="bulletins",
    )  # fmt: skip

    class Meta:
        verbose_name = "bulletin de paie"
        verbose_name_plural = "bulletins de paie"
        ordering = ["pk"]
        default_permissions = ()
        constraints = [
            models.UniqueConstraint(fields=["cloture", "agent"], name="bulletinpaie_unique"),
            models.CheckConstraint(
                condition=Q(net=F("total_brut") + F("avantages") - F("total_retenues"), net__gte=0),
                name="bulletinpaie_net_exact",
                violation_error_message=BULLETIN_FAUX,
            ),
        ]

    def __str__(self):
        return f"{self.matricule} {self.cloture.periode.mois:%m/%Y}"


class RappelPaie(BulletinFige):
    """What a payslip settles of an earlier month (retroactive adjustments D1, D13,
    specs/2026-12-16-retroactive-adjustments): how that month was computed this time, which the
    next adjustment starts from, and why it changed. Its amounts are lines of the payslip."""

    bulletin = models.ForeignKey(
        BulletinPaie, verbose_name="bulletin", on_delete=models.PROTECT, related_name="rappels"
    )
    mois = models.DateField("mois concerné")
    # As in BulletinPaie; None when the agent is no longer due anything for that month.
    detail = models.JSONField("détail du calcul", null=True, encoder=DjangoJSONEncoder)
    causes = models.JSONField("causes", default=list)

    class Meta:
        verbose_name = "rappel de paie"
        verbose_name_plural = "rappels de paie"
        ordering = ["mois", "pk"]
        default_permissions = ()
        constraints = [
            models.UniqueConstraint(fields=["bulletin", "mois"], name="rappelpaie_unique"),
        ]

    def __str__(self):
        return f"Rappel {self.mois:%m/%Y}, {self.bulletin}"


class LigneBulletin(BulletinFige):
    """A line of the payslip (payroll run D7), with its item as it was. Days go with a monthly
    amount, a quantity with a unit rate, a base with a rate in percent.

    Five kinds of lines are not what the month was due: the CNSS caught up (`mois` alone), an
    adjustment (`rappel`, with its `mois`), the trop-perçu, the instalment of a loan (`pret`) and
    the lines of a final settlement (`decompte`). Only the second and the third can be negative."""

    bulletin = models.ForeignKey(
        BulletinPaie, verbose_name="bulletin", on_delete=models.PROTECT, related_name="lignes"
    )
    rubrique = models.ForeignKey(
        RubriquePaie, verbose_name="rubrique", on_delete=models.PROTECT, related_name="+"
    )
    libelle = models.CharField("libellé", max_length=150)
    libelle_en = models.CharField("libellé anglais", max_length=150)
    nature = models.CharField("nature", max_length=30, choices=NatureRubrique.choices)
    ordre = models.PositiveSmallIntegerField("ordre")
    precision = models.CharField("précision", max_length=50, blank=True)  # a band of overtime

    jours = models.PositiveSmallIntegerField("jours", null=True)
    mensuel = models.DecimalField("montant mensuel (USD)", null=True, **MONTANT)
    quantite = models.DecimalField("quantité", null=True, **MONTANT)
    taux_unitaire = models.DecimalField("taux unitaire (USD)", null=True, **MONTANT)
    base = models.DecimalField("base (USD)", null=True, **MONTANT)
    taux = models.DecimalField("taux (%)", null=True, max_digits=7, decimal_places=2)
    montant = models.DecimalField("montant (USD)", **MONTANT)
    # The CNSS of an agent whose affiliation is pending: zero, caught up later (D15).
    en_attente = models.BooleanField("affiliation en cours", default=False)
    # The past month whose CNSS this line catches up (D18), or that it adjusts; null for this
    # month's own lines.
    mois = models.DateField("mois concerné", null=True)
    rappel = models.ForeignKey(
        RappelPaie, verbose_name="rappel", on_delete=models.PROTECT, null=True,
        related_name="lignes",
    )  # fmt: skip
    # What the net pay could not bear, left to the next one (retroactive adjustments D10).
    reporte = models.BooleanField("reporté à la paie suivante", default=False)
    # The instalment of a loan, and what was left to repay after it (advances and loans D7, D16).
    pret = models.ForeignKey(
        "paie.Pret", verbose_name="prêt", on_delete=models.PROTECT, null=True,
        related_name="lignes",
    )  # fmt: skip
    reste = models.DecimalField("reste dû (USD)", null=True, **MONTANT)
    # A line of the final settlement: not what the month was due (final settlement D13).
    decompte = models.BooleanField("décompte final", default=False)

    class Meta:
        verbose_name = "ligne de bulletin"
        verbose_name_plural = "lignes de bulletin"
        ordering = ["pk"]
        default_permissions = ()
        constraints = [
            models.CheckConstraint(
                condition=Q(montant__gt=0)
                | Q(montant=0, en_attente=True)
                | Q(montant__lt=0, rappel__isnull=False)
                | Q(montant__lt=0, reporte=True),
                name="lignebulletin_montant_signe",
            ),
            models.UniqueConstraint(
                fields=["bulletin", "mois"],
                condition=Q(rappel__isnull=True),
                name="lignebulletin_mois_unique",
            ),
            models.UniqueConstraint(fields=["bulletin", "pret"], name="lignebulletin_pret_unique"),
            models.CheckConstraint(
                condition=Q(pret__isnull=True, reste__isnull=True)
                | Q(pret__isnull=False, reste__gte=0),
                name="lignebulletin_pret_reste",
            ),
        ]

    def __str__(self):
        return f"{self.libelle} : {self.montant}"

    @property
    def est_rappel(self) -> bool:
        """Without a query, saved or not."""
        return self.rappel_id is not None or self._state.fields_cache.get("rappel") is not None


# The control report (specs/2026-12-16-control-report).


class CauseEcart(models.TextChoices):
    """Why an agent's pay differs from another month's (control report D6), in display order."""

    ENTREE = "entree", "Entrée"
    SORTIE = "sortie", "Sortie"
    JOURS = "jours", "Jours en service"
    GRADE = "grade", "Changement de grade"
    ANNUITE = "annuite", "Annuité"
    DEPENDANTS = "dependants", "Dépendants"
    ABSENCE = "absence", "Absence injustifiée"
    MALADIE = "maladie", "Maladie ou maternité"
    HEURES_SUP = "heures_sup", "Heures supplémentaires"
    INTERIM = "interim", "Intérim"
    DECISION = "decision", "Retenue sur décision"
    SCOLARITE = "scolarite", "Prime de scolarité"
    AFFILIATION = "affiliation", "Affiliation CNSS"
    RATTRAPAGE = "rattrapage", "Rattrapage CNSS"
    RAPPEL = "rappel", "Rappel"
    TROP_PERCU = "trop_percu", "Trop-perçu"
    PRET = "pret", "Prêt ou avance"
    DECOMPTE = "decompte", "Décompte final"
    SAISIE = "saisie", "Élément saisi"
    BAREME = "bareme", "Barème"
    RUBRIQUE = "rubrique", "Rubrique"
    PARAMETRE = "parametre", "Paramètre"
    ARRONDI = "arrondi", "Arrondi"
    SANS_CAUSE = "sans_cause", "Sans cause trouvée"


class JustificationEcart(BaseModel):
    """Why Rémunération accepts an anomaly of the month (control report D11 to D13). It holds
    as long as the anomaly still reads `constat`. Written through apps.paie.justifications."""

    module = "paie"

    periode = models.ForeignKey(
        PeriodePaie, verbose_name="période", on_delete=models.PROTECT, related_name="justifications"
    )
    agent = models.ForeignKey(
        "agents.Agent", verbose_name="agent", on_delete=models.PROTECT, related_name="+"
    )
    cause = models.CharField("cause", max_length=20, choices=CauseEcart.choices)
    constat = models.TextField("écart constaté")
    motif = models.CharField("justification", max_length=500)

    class Meta:
        verbose_name = "justification d'écart"
        verbose_name_plural = "justifications d'écart"
        ordering = ["pk"]
        default_permissions = ()
        permissions = [("justifier_ecarts", "Peut justifier les écarts de la paie du mois")]
        constraints = [
            models.UniqueConstraint(
                fields=["periode", "agent", "cause"], name="justificationecart_unique"
            ),
        ]

    def __str__(self):
        return f"{self.get_cause_display()}, {self.agent.matricule}, {self.periode}"

    def _verifier_ouvert(self) -> None:
        if PeriodePaie.objects.get(pk=self.periode_id).etat == EtatPeriode.CLOTUREE:
            raise PermissionError(PERIODE_CLOTUREE)

    def save(self, **kwargs):
        self._verifier_ouvert()
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        self._verifier_ouvert()
        return super().delete(*args, **kwargs)


# The header of the payslip (payslip D16 to D20, specs/2026-12-16-payslip-pdf).

EN_TETE_EXISTE = "Il y a déjà un en-tête à cette date."


def chemin_logo(instance, filename) -> str:
    """Never the uploaded name."""
    return f"paie/logos/{uuid.uuid4().hex}"


class EnTeteBulletin(BaseModel):
    """What heads the payslips from date_effet until the next version: the address and, instead of
    the logo SyRH comes with, another one. Written through apps.paie.en_tetes, never deleted."""

    module = "paie"

    date_effet = models.DateField(
        "date d'effet", unique=True, error_messages={"unique": EN_TETE_EXISTE}
    )
    adresse = models.CharField("adresse", max_length=330, help_text="Quatre lignes au plus.")
    logo = models.FileField(
        "logo", storage=get_document_storage, upload_to=chemin_logo, max_length=100, blank=True
    )

    class Meta:
        verbose_name = "en-tête du bulletin"
        verbose_name_plural = "en-têtes du bulletin"
        ordering = ["-date_effet"]
        default_permissions = NO_DELETE

    def __str__(self):
        return f"En-tête du bulletin au {self.date_effet:%d/%m/%Y}"


ORDRE_FIGE = "Un ordre de virement ne change plus et n'est jamais supprimé."
DEJA_PAYE = "Un agent n'est payé qu'une fois par mois."
CHAMPS_RETOUR = {"retour_motif", "retour_le", "retour_par"}


class OrdreVirement(BaseModel):
    """What the banks are asked to pay for a closed month (bank transfer D14,
    specs/2026-12-16-bank-transfer). Made through apps.paie.virements only, then frozen."""

    module = "paie"

    cloture = models.ForeignKey(
        CloturePaie, verbose_name="clôture", on_delete=models.PROTECT, related_name="ordres"
    )
    numero = models.PositiveSmallIntegerField("numéro")
    jour = models.DateField("jour de l'ordre")
    agents = models.PositiveIntegerField("agents")
    montant = models.DecimalField("montant (USD)", **MONTANT)

    class Meta:
        verbose_name = "ordre de virement"
        verbose_name_plural = "ordres de virement"
        ordering = ["numero"]
        default_permissions = ("view",)
        permissions = [
            ("creer_virement", "Créer un ordre de virement"),
            ("signaler_retour", "Signaler un virement retourné par la banque"),
        ]
        constraints = [
            models.UniqueConstraint(fields=["cloture", "numero"], name="ordrevirement_unique"),
        ]

    def __str__(self):
        return f"Ordre de virement n° {self.numero}, paie {self.cloture.periode.mois:%m/%Y}"

    def save(self, **kwargs):
        if not self._state.adding:
            raise PermissionError(ORDRE_FIGE)
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(ORDRE_FIGE)


class LigneVirement(BaseModel):
    """One agent of an order, with the account and the name as they were (D14). Written in bulk
    with the order that audits it; only the return of the transfer changes it later (D17)."""

    module = "paie"

    ordre = models.ForeignKey(
        OrdreVirement, verbose_name="ordre", on_delete=models.PROTECT, related_name="lignes"
    )
    bulletin = models.ForeignKey(
        BulletinPaie, verbose_name="bulletin", on_delete=models.PROTECT, related_name="virements"
    )
    matricule = models.CharField("matricule", max_length=20)
    nom = models.CharField("nom", max_length=310)
    compte = models.ForeignKey(
        "agents.CompteBancaire",
        verbose_name="compte bancaire",
        on_delete=models.PROTECT,
        related_name="virements",
    )
    banque = models.ForeignKey(
        "referentiels.Banque", verbose_name="banque", on_delete=models.PROTECT, related_name="+"
    )
    banque_code = models.CharField("code de la banque", max_length=20)
    banque_nom = models.CharField("nom de la banque", max_length=150)
    numero_compte = models.CharField("numéro de compte", max_length=40)
    montant = models.DecimalField("montant (USD)", **MONTANT)
    retour_motif = models.TextField("motif du retour", blank=True)
    retour_le = models.DateTimeField("retourné le", null=True, editable=False)
    retour_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="retour signalé par",
        on_delete=models.PROTECT,
        null=True,
        editable=False,
        related_name="+",
    )

    class Meta:
        verbose_name = "ligne de virement"
        verbose_name_plural = "lignes de virement"
        ordering = ["pk"]
        default_permissions = ()
        constraints = [
            # An agent is paid once per month (D15).
            models.UniqueConstraint(
                fields=["bulletin"],
                condition=Q(retour_le=None),
                name="lignevirement_payee_une_fois",
                violation_error_message=DEJA_PAYE,
            ),
            models.CheckConstraint(condition=Q(montant__gt=0), name="lignevirement_montant"),
        ]

    def __str__(self):
        return f"{self.matricule} — {self.ordre}"

    def save(self, **kwargs):
        if self._state.adding or set(kwargs.get("update_fields") or ()) != CHAMPS_RETOUR:
            raise PermissionError(ORDRE_FIGE)
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(ORDRE_FIGE)


# The loans and the advances of the ARPTC (specs/2026-12-16-advances-and-loans).

PRET_FIGE = (
    "Un prêt validé ne change plus : suspendez-le, enregistrez un remboursement ou arrêtez-le."
)
CHANGEMENT_FIGE = "Un changement validé ne se modifie plus."
PRET_RETIRE = "Cette saisie a été retirée."
PRET_EN_VALIDATION = "Cette saisie est en cours de validation : elle ne peut pas être modifiée."
PRET_JAMAIS_SUPPRIME = "Un prêt et ses changements ne sont jamais supprimés."
PREMIER_JOUR = "Choisissez un mois."
MONTANT_POSITIF = "Indiquez un montant supérieur à zéro."
MOIS_PRET_MAX = 120
MOIS_SUSPENSION_MAX = 24
MOIS_PRET = f"Indiquez un nombre de mois, de 1 à {MOIS_PRET_MAX}."
MOIS_SUSPENSION = f"Indiquez un nombre de mois, de 1 à {MOIS_SUSPENSION_MAX}."


class SaisieValidee(BaseModel):
    """A row of the circuit of validation: frozen while it waits, once validated and once withdrawn
    (advances and loans D5). Written through apps.paie.prets or apps.paie.decomptes only, which
    fill `operation`."""

    module = "paie"
    FIGE = ""
    JAMAIS_SUPPRIME = PRET_JAMAIS_SUPPRIME

    retire = models.BooleanField("retiré", default=False, editable=False)

    class Meta:
        abstract = True

    def save(self, **kwargs):
        if not self._state.adding:
            avant = type(self)._base_manager.select_related("operation").get(pk=self.pk)
            statut = avant.operation.statut
            if avant.retire:
                raise ValidationError(PRET_RETIRE)
            if statut in EN_COURS:
                raise ValidationError(PRET_EN_VALIDATION)
            if statut == StatutOperation.VALIDEE:
                raise ValidationError(self.FIGE)
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(self.JAMAIS_SUPPRIME)


class NaturePret(models.TextChoices):
    """D2, in the order they are withheld (D10): their values sort that way. A bank's loan comes
    after the ARPTC's own (bank loan deductions D8, specs/2026-12-18-bank-loan-deductions)."""

    AVANCE = "avance", "Avance sur salaire"
    PRET = "pret", "Prêt"
    BANCAIRE = "pret_bancaire", "Prêt bancaire"

    @property
    def role(self) -> str:
        """The item of its instalments."""
        return {
            NaturePret.AVANCE: RoleRubrique.AVANCE,
            NaturePret.PRET: RoleRubrique.PRET,
            NaturePret.BANCAIRE: RoleRubrique.PRET_BANCAIRE,
        }[self]


class CausePret(models.TextChoices):
    """Why a bank's loan is withheld by the ARPTC (bank loan deductions D4, D5)."""

    CHANGEMENT_BANQUE = "changement_banque", "Changement de banque"
    DECES = "deces", "Décès"


def chemin_courrier(instance, filename) -> str:
    """paie/courriers/<yyyy>/<mm>/<uuid>, never the original name (bank loan deductions D3)."""
    now = timezone.now()
    return f"paie/courriers/{now:%Y}/{now:%m}/{uuid.uuid4().hex}"


class Pret(SaisieValidee):
    """What the ARPTC lent to an agent, withheld from their pay month after month (D1 to D4). What
    is left to repay is never stored: apps.paie.prets reads it from the payslips (D7)."""

    FIGE = PRET_FIGE

    agent = models.ForeignKey(
        "agents.Agent", verbose_name="agent", on_delete=models.PROTECT, related_name="prets"
    )
    nature = models.CharField("nature", max_length=15, choices=NaturePret.choices)
    montant = models.DecimalField("montant (USD)", **MONTANT)
    premier_mois = models.DateField("premier mois de retenue")
    nombre_mois = models.PositiveSmallIntegerField("nombre de mois")
    motif = models.CharField("motif", max_length=255)
    # A bank's loan only (bank loan deductions D2, D3): its bank, its cause and the bank's letter.
    banque = models.ForeignKey(
        "referentiels.Banque",
        verbose_name="banque prêteuse",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    cause = models.CharField("cause", max_length=20, choices=CausePret.choices, blank=True)
    reference = models.CharField("référence de la banque", max_length=50, blank=True)
    courrier = models.FileField(
        "courrier de la banque",
        storage=get_document_storage,
        upload_to=chemin_courrier,
        max_length=100,
        blank=True,
    )
    courrier_nom = models.CharField("nom du courrier déposé", max_length=150, blank=True)
    courrier_type = models.CharField("format du courrier", max_length=30, blank=True)
    courrier_taille = models.PositiveIntegerField("taille du courrier (octets)", default=0)
    operation = models.OneToOneField(
        "validations.Operation",
        verbose_name="opération",
        on_delete=models.PROTECT,
        editable=False,
        related_name="pret",
    )

    class Meta:
        verbose_name = "prêt ou avance"
        verbose_name_plural = "prêts et avances"
        ordering = ["-premier_mois", "-pk"]
        default_permissions = ("view",)
        permissions = [("saisir_prets", "Peut saisir les prêts et les avances")]
        constraints = [
            models.CheckConstraint(
                condition=Q(montant__gt=0),
                name="pret_montant_positif",
                violation_error_message=MONTANT_POSITIF,
            ),
            models.CheckConstraint(
                condition=Q(nombre_mois__gte=1, nombre_mois__lte=MOIS_PRET_MAX),
                name="pret_nombre_mois",
                violation_error_message=MOIS_PRET,
            ),
            models.CheckConstraint(
                condition=Q(premier_mois__day=1),
                name="pret_premier_mois",
                violation_error_message=PREMIER_JOUR,
            ),
            # A bank, a cause and a letter for a bank's loan, none for the ARPTC's (D2, D3).
            models.CheckConstraint(
                condition=(
                    Q(nature=NaturePret.BANCAIRE, banque__isnull=False, cause__in=CausePret.values)
                    & ~Q(courrier="")
                    & ~Q(courrier_nom="")
                    & ~Q(courrier_type="")
                    & Q(courrier_taille__gt=0)
                )
                | (
                    ~Q(nature=NaturePret.BANCAIRE)
                    & Q(banque__isnull=True, cause="", reference="", courrier="")
                    & Q(courrier_nom="", courrier_type="", courrier_taille=0)
                ),
                name="pret_bancaire_selon_nature",
            ),
        ]

    def __str__(self):
        return f"{self.get_nature_display()} de {self.montant} USD, {self.agent.matricule}"

    @property
    def bancaire(self) -> bool:
        return self.nature == NaturePret.BANCAIRE

    @property
    def mensualite(self) -> Decimal:
        """Rounded up, so that the last instalment is the lightest (D4)."""
        return (self.montant / self.nombre_mois).quantize(Decimal("0.01"), ROUND_UP)


class GenreChangement(models.TextChoices):
    """What can happen to a validated loan (D13)."""

    SUSPENSION = "suspension", "Suspension"
    REMBOURSEMENT = "remboursement", "Remboursement anticipé"
    ARRET = "arret", "Arrêt de la retenue"


class ChangementPret(SaisieValidee):
    """A suspension has its months, a repayment its amount and the day it was received, an end of
    the deduction neither (D13)."""

    FIGE = CHANGEMENT_FIGE

    pret = models.ForeignKey(
        Pret, verbose_name="prêt", on_delete=models.PROTECT, related_name="changements"
    )
    genre = models.CharField("genre", max_length=15, choices=GenreChangement.choices)
    premier_mois = models.DateField("premier mois suspendu", null=True, blank=True)
    nombre_mois = models.PositiveSmallIntegerField("nombre de mois", null=True, blank=True)
    montant = models.DecimalField("montant (USD)", null=True, blank=True, **MONTANT)
    recu_le = models.DateField("reçu le", null=True, blank=True)
    motif = models.CharField("motif", max_length=255)
    operation = models.OneToOneField(
        "validations.Operation",
        verbose_name="opération",
        on_delete=models.PROTECT,
        editable=False,
        related_name="changement_pret",
    )

    class Meta:
        verbose_name = "changement d'un prêt"
        verbose_name_plural = "changements des prêts"
        ordering = ["pk"]
        default_permissions = ("view",)
        constraints = [
            models.CheckConstraint(
                condition=Q(
                    genre=GenreChangement.SUSPENSION,
                    premier_mois__day=1,
                    nombre_mois__gte=1,
                    nombre_mois__lte=MOIS_SUSPENSION_MAX,
                    montant__isnull=True,
                    recu_le__isnull=True,
                )
                | Q(
                    genre=GenreChangement.REMBOURSEMENT,
                    premier_mois__isnull=True,
                    nombre_mois__isnull=True,
                    montant__gt=0,
                    recu_le__isnull=False,
                )
                | Q(
                    genre=GenreChangement.ARRET,
                    premier_mois__isnull=True,
                    nombre_mois__isnull=True,
                    montant__isnull=True,
                    recu_le__isnull=True,
                ),
                name="changementpret_selon_genre",
            ),
        ]

    def __str__(self):
        return f"{self.get_genre_display()} — {self.pret}"


# The final settlement (specs/2026-12-17-final-settlement).

DECOMPTE_FIGE = "Un décompte final validé ne change plus : annulez-le et saisissez-en un autre."
DECOMPTE_JAMAIS_SUPPRIME = "Un décompte final n'est jamais supprimé."
DECOMPTE_ANNULATION = "Seul un décompte validé s'annule."
DECOMPTE_DOUBLE = "Cette rubrique est déjà dans le décompte."
JOURS_CONGE_MAX = 365
JOURS_CONGE = f"Indiquez un nombre de jours, par demi-journée, de 0 à {JOURS_CONGE_MAX}."


class DecompteFinal(SaisieValidee):
    """What the ARPTC still owes an agent who leaves, paid with a month (final settlement D1 to D6):
    the leave not taken and the typed lines. What the agent owes is never stored here: the pay
    reads it. Once validated, only its cancellation changes it."""

    FIGE = DECOMPTE_FIGE
    JAMAIS_SUPPRIME = DECOMPTE_JAMAIS_SUPPRIME
    ANNULATION = {"retire", "motif_annulation"}

    agent = models.ForeignKey(
        "agents.Agent", verbose_name="agent", on_delete=models.PROTECT, related_name="decomptes"
    )
    # The balance on the last day of service, as read at the entry; None without a history (D3).
    solde_conge = models.DecimalField(
        "solde de congé", max_digits=6, decimal_places=1, null=True, blank=True
    )
    jours_conge = models.DecimalField("jours de congé payés", max_digits=4, decimal_places=1)
    motif_conge = models.CharField("motif du nombre de jours", max_length=255, blank=True)
    motif_annulation = models.CharField(
        "motif de l'annulation", max_length=255, blank=True, editable=False
    )
    operation = models.OneToOneField(
        "validations.Operation",
        verbose_name="opération",
        on_delete=models.PROTECT,
        editable=False,
        related_name="decompte_final",
    )

    class Meta:
        verbose_name = "décompte final"
        verbose_name_plural = "décomptes finals"
        ordering = ["-pk"]
        default_permissions = ("view",)
        permissions = [("saisir_decomptes", "Peut saisir les décomptes finals")]
        constraints = [
            models.CheckConstraint(
                condition=Q(jours_conge__gte=0, jours_conge__lte=JOURS_CONGE_MAX),
                name="decomptefinal_jours_conge",
                violation_error_message=JOURS_CONGE,
            ),
        ]

    def __str__(self):
        return f"Décompte final, {self.agent.matricule}"

    def save(self, **kwargs):
        if not self._state.adding and set(kwargs.get("update_fields") or ()) == self.ANNULATION:
            avant = type(self).objects.select_related("operation").get(pk=self.pk)
            if avant.retire or avant.operation.statut != StatutOperation.VALIDEE:
                raise ValidationError(DECOMPTE_ANNULATION)
            return super(SaisieValidee, self).save(**kwargs)
        return super().save(**kwargs)


class LigneDecompte(BaseModel):
    """An indemnity, or a deduction, of a final settlement (D4). It follows the décompte: frozen
    with it, and replaced when a rejected one is corrected."""

    module = "paie"

    decompte = models.ForeignKey(
        DecompteFinal, verbose_name="décompte", on_delete=models.PROTECT, related_name="lignes"
    )
    rubrique = models.ForeignKey(
        RubriquePaie, verbose_name="rubrique", on_delete=models.PROTECT, related_name="+"
    )
    montant = models.DecimalField("montant (USD)", **MONTANT)
    motif = models.CharField("motif", max_length=255)

    class Meta:
        verbose_name = "ligne de décompte final"
        verbose_name_plural = "lignes de décompte final"
        ordering = ["pk"]
        default_permissions = ()
        constraints = [
            models.UniqueConstraint(
                fields=["decompte", "rubrique"],
                name="lignedecompte_unique",
                violation_error_message=DECOMPTE_DOUBLE,
            ),
            models.CheckConstraint(
                condition=Q(montant__gt=0),
                name="lignedecompte_montant_positif",
                violation_error_message=MONTANT_POSITIF,
            ),
        ]

    def __str__(self):
        return f"{self.rubrique.libelle}, {self.decompte}"

    def _verifier(self) -> None:
        decompte = DecompteFinal.objects.select_related("operation").get(pk=self.decompte_id)
        if decompte.retire or decompte.operation.statut not in MODIFIABLES:
            raise ValidationError(DECOMPTE_FIGE)

    def save(self, **kwargs):
        self._verifier()
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        self._verifier()
        return super().delete(*args, **kwargs)


class StatutLot(models.TextChoices):
    EN_ATTENTE = "en_attente", "En attente"
    EN_COURS = "en_cours", "En cours"
    TERMINE = "termine", "Terminé"


class LotEnvoi(BaseModel):
    """One sending of a month's payslips by email, first or again (payslips by email D9 to D11,
    D16). Its creation and its end are in the audit log, with the counts; the outcome of each
    payslip is an EnvoiBulletin."""

    module = "paie"

    periode = models.ForeignKey(
        PeriodePaie, verbose_name="période", on_delete=models.PROTECT, related_name="envois"
    )
    statut = models.CharField(
        "état", max_length=10, choices=StatutLot.choices, default=StatutLot.EN_ATTENTE
    )
    debut = models.DateTimeField("commencé le", null=True, blank=True)
    fin = models.DateTimeField("terminé le", null=True, blank=True)
    envoyes = models.PositiveIntegerField("envoyés", default=0)
    sans_adresse = models.PositiveIntegerField("sans adresse", default=0)
    decedes = models.PositiveIntegerField("décédés", default=0)
    echecs = models.PositiveIntegerField("échecs", default=0)
    erreur = models.TextField("erreur", blank=True)

    class Meta:
        verbose_name = "envoi des bulletins"
        verbose_name_plural = "envois des bulletins"
        ordering = ["-date_creation", "-pk"]
        default_permissions = NO_DELETE
        constraints = [
            # The same month is never sent twice at once (D9).
            models.UniqueConstraint(
                fields=["periode"],
                condition=~Q(statut="termine"),
                name="lotenvoi_un_actif_par_mois",
            ),
        ]

    def __str__(self):
        return f"Envoi des bulletins de {self.periode.mois:%m/%Y}"


class IssueEnvoi(models.TextChoices):
    ENVOYE = "envoye", "Envoyé"
    SANS_ADRESSE = "sans_adresse", "Sans adresse"
    DECEDE = "decede", "Décédé"
    ECHEC = "echec", "Échec"


class EnvoiBulletin(BaseModel):
    """What became of a payslip sent by email (payslips by email D10, D13): written in bulk by
    the worker, the sending being in the audit log (LotEnvoi). Never the address."""

    module = "paie"

    bulletin = models.OneToOneField(
        "paie.BulletinPaie",
        verbose_name="bulletin",
        on_delete=models.PROTECT,
        related_name="envoi",
    )
    lot = models.ForeignKey(
        LotEnvoi, verbose_name="dernier envoi", on_delete=models.PROTECT, related_name="issues"
    )
    issue = models.CharField("issue", max_length=12, choices=IssueEnvoi.choices)
    le = models.DateTimeField("le")
    erreur = models.TextField("réponse du serveur", blank=True)
    tentatives = models.PositiveSmallIntegerField("tentatives", default=1)

    class Meta:
        verbose_name = "envoi d'un bulletin"
        verbose_name_plural = "envois des bulletins"
        default_permissions = NO_DELETE

    def __str__(self):
        return f"{self.bulletin} : {self.get_issue_display()}"


# The parallel run (specs/2026-12-22-parallel-run): the months the official payroll still pays.

DOUBLE_DEMARREE = "Une double paie est déjà enregistrée : il n'y en a qu'une."


class DoublePaie(BaseModel):
    """The parallel run (D1): its first month. The following ones belong to it until the approved
    switch. A single row, written through apps.paie.double_paie."""

    module = "paie"

    premier_mois = models.DateField("premier mois", help_text="Premier jour du mois.")

    class Meta:
        verbose_name = "double paie"
        verbose_name_plural = "double paie"
        default_permissions = ("view",)
        permissions = [("gerer_double_paie", "Peut tenir la double paie et soumettre la bascule")]
        constraints = [
            models.CheckConstraint(
                condition=Q(id=1),
                name="doublepaie_une_seule",
                violation_error_message=DOUBLE_DEMARREE,
            ),
            models.CheckConstraint(
                condition=Q(premier_mois__day=1), name="doublepaie_premier_jour"
            ),
        ]

    def __str__(self):
        return f"Double paie depuis {self.premier_mois:%m/%Y}"


class PaieOfficielle(BaseModel):
    """What the official payroll paid for a month, as imported (D6 to D9). An import replaces the
    former one; the audit log keeps who imported what, without the figures.

    `donnees` holds the items of the file (`colonnes`: cle, code, libelle, nature) and, by agent
    number, their amounts other than zero (`postes`), `autres_gains`, `autres_retenues` and `net`,
    as text with two decimals."""

    module = "paie"
    HORS_AUDIT = ("donnees",)

    periode = models.OneToOneField(
        PeriodePaie,
        verbose_name="période",
        on_delete=models.PROTECT,
        related_name="paie_officielle",
    )
    agents = models.PositiveIntegerField("agents payés")
    net = models.DecimalField("net à payer (USD)", **TOTAL)
    donnees = models.JSONField("montants")

    class Meta:
        verbose_name = "paie officielle d'un mois"
        verbose_name_plural = "paies officielles"
        ordering = ["-periode__mois"]
        default_permissions = ()

    def __str__(self):
        return f"Paie officielle {self.periode.mois:%m/%Y}"


class CauseDouble(models.TextChoices):
    """Why the two payrolls differ (D14)."""

    SYRH = "syrh", "Erreur dans SyRH"
    OFFICIELLE = "officielle", "Erreur de la paie officielle"
    REGLE = "regle", "Règle différente"
    ARRONDI = "arrondi", "Arrondi"
    AUTRE = "autre", "Autre"


class ExplicationDouble(BaseModel):
    """Why an item of an agent differs between the two payrolls (D14 to D16). It holds as long as
    both amounts are those it explains; None is an agent that side does not pay."""

    module = "paie"

    periode = models.ForeignKey(
        PeriodePaie,
        verbose_name="période",
        on_delete=models.PROTECT,
        related_name="explications_double",
    )
    agent = models.ForeignKey(
        "agents.Agent", verbose_name="agent", on_delete=models.PROTECT, related_name="+"
    )
    poste = models.CharField("rubrique", max_length=60)
    cause = models.CharField("cause", max_length=20, choices=CauseDouble.choices)
    motif = models.CharField("explication", max_length=500)
    syrh = models.DecimalField("montant de SyRH (USD)", null=True, **MONTANT)
    officiel = models.DecimalField("montant officiel (USD)", null=True, **MONTANT)

    class Meta:
        verbose_name = "explication d'un écart avec la paie officielle"
        verbose_name_plural = "explications des écarts avec la paie officielle"
        ordering = ["pk"]
        default_permissions = ()
        constraints = [
            models.UniqueConstraint(
                fields=["periode", "agent", "poste"], name="explicationdouble_unique"
            ),
        ]

    def __str__(self):
        return f"{self.poste}, {self.agent.matricule}, {self.periode}"


class BasculePaie(BaseModel):
    """One submission of the switch to the circuit (D17 to D19): from `mois`, SyRH pays. A rejected
    one is kept and marked `remplace` when the switch is submitted again. `resume` is what the
    approvers decide on: the two months compared."""

    module = "paie"

    double = models.ForeignKey(
        DoublePaie, verbose_name="double paie", on_delete=models.PROTECT, related_name="bascules"
    )
    operation = models.OneToOneField(
        "validations.Operation",
        verbose_name="opération",
        on_delete=models.PROTECT,
        related_name="bascule_paie",
    )
    mois = models.DateField("premier mois payé par SyRH")
    resume = models.JSONField("mois comparés")
    remplace = models.BooleanField("remplacée", default=False, editable=False)

    class Meta:
        verbose_name = "bascule vers la paie de SyRH"
        verbose_name_plural = "bascules vers la paie de SyRH"
        ordering = ["-pk"]
        default_permissions = ()
        constraints = [
            models.UniqueConstraint(
                fields=["double"], condition=Q(remplace=False), name="basculepaie_une_en_cours"
            ),
        ]

    def __str__(self):
        return f"Bascule en {self.mois:%m/%Y}"

    def save(self, **kwargs):
        if not self._state.adding and set(kwargs.get("update_fields") or ()) != {"remplace"}:
            raise PermissionError("Une bascule soumise ne change plus.")
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("Une bascule n'est jamais supprimée.")
