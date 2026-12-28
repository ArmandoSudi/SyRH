"""Reference data (roadmap milestone 1).

Organisation: sites and organisation units (specs/2026-11-18-organisation).
Classification: catégories, grades, échelons (specs/2026-11-18-classification).
Fonctions: job functions (specs/2026-11-18-fonctions).
Contract types (specs/2026-11-19-contract-types).
Document types and the documents each event requires (specs/2026-11-19-document-types).
Exit reasons and suspension types (specs/2026-11-19-exit-suspension-reasons).
Banks (specs/2026-11-19-banks).
General parameters (specs/2026-11-20-general-parameters).
Alert types (specs/2026-12-03-alert-engine).

Rules that only read the row itself are database constraints; rules that read
other rows (levels, periods, fixed fields) live in check_rules(), called by
clean() and save().
"""

import functools
import operator
import re
from datetime import date
from typing import NamedTuple

from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import ArrayField, DateRangeField, RangeOperators
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Case, F, Func, IntegerField, Q, Value, When

from apps.core.models import NO_DELETE, BaseModel, BaseQuerySet


def fr(day: date) -> str:
    return day.strftime("%d/%m/%Y")


def open_on(day: date) -> Q:
    """Rows open on a day: the closing date is the first day closed (D7)."""
    return Q(date_fermeture__isnull=True) | Q(date_fermeture__gt=day)


def still_open_after(day: date | None) -> Q:
    """Rows that stay open after a closing day (all rows when day is None)."""
    if day is None:
        return Q()
    return Q(date_fermeture__isnull=True) | Q(date_fermeture__gt=day)


def raise_if(errors: dict[str, list[str]]) -> None:
    if errors:
        raise ValidationError(errors)


CLOSING_AFTER_OPENING = "La date de fermeture doit être postérieure à la date d'ouverture."


def check_closing_after_opening(row) -> None:
    """Refuse a closing date on or before the opening date, on the field itself.

    An error on date_fermeture makes full_clean() skip the constraints that use
    it. Without this, the exclusion constraints would build a date range ending
    before it starts, which PostgreSQL refuses with an error instead of a message.
    """
    start, end = row.date_ouverture, row.date_fermeture
    if start is not None and end is not None and end <= start:
        raise_if({"date_fermeture": [CLOSING_AFTER_OPENING]})


class SiteQuerySet(BaseQuerySet):
    def ouverts(self, day: date):
        return self.filter(open_on(day))


class Site(BaseModel):
    """An ARPTC site: the head office or a provincial representation (D5, D6)."""

    module = "referentiels"

    code = models.CharField("code", max_length=20, unique=True)
    nom = models.CharField("nom", max_length=150)
    ville = models.CharField("ville", max_length=100)
    siege = models.BooleanField("siège", default=False)
    date_fermeture = models.DateField("date de fermeture", null=True, blank=True)

    objects = SiteQuerySet.as_manager()

    class Meta:
        verbose_name = "site"
        verbose_name_plural = "sites"
        ordering = ["-siege", "code"]
        default_permissions = NO_DELETE
        constraints = [
            models.UniqueConstraint(
                fields=["siege"],
                condition=Q(siege=True, date_fermeture__isnull=True),
                name="site_un_seul_siege_ouvert",
                violation_error_message="Un autre site ouvert est déjà le siège.",
            ),
        ]

    def __str__(self):
        return f"{self.code} — {self.nom}"

    def check_rules(self) -> None:
        """A site cannot close while a unit located there stays open (D11)."""
        if self.code:
            self.code = self.code.strip().upper()
        if self.pk is None or self.date_fermeture is None:
            return
        open_units = self.unites.filter(still_open_after(self.date_fermeture))
        if open_units.exists():
            names = ", ".join(u.code for u in open_units[:5])
            raise_if(
                {
                    "date_fermeture": [
                        "Des unités de ce site restent ouvertes après cette date : "
                        f"{names}. Fermez-les d'abord."
                    ]
                }
            )

    def clean(self):
        super().clean()
        self.check_rules()

    def save(self, **kwargs):
        self.check_rules()
        super().save(**kwargs)


class DateRange(Func):
    function = "daterange"
    output_field = DateRangeField()


class UniteQuerySet(BaseQuerySet):
    def ouvertes(self, day: date):
        return self.filter(date_ouverture__lte=day).filter(open_on(day))


class UniteOrganisationnelle(BaseModel):
    """A direction, département, service or bureau, in a tree (D1 to D4).

    Type, parent and site never change: a restructuring closes the unit and
    opens new ones (D8). A unit is open from date_ouverture included to
    date_fermeture excluded (D7).
    """

    module = "referentiels"

    class Type(models.TextChoices):
        DIRECTION = "direction", "Direction"
        DEPARTEMENT = "departement", "Département"
        SERVICE = "service", "Service"
        BUREAU = "bureau", "Bureau"

    # Level of each type: a parent's level is strictly lower (D2).
    NIVEAUX = {Type.DIRECTION: 1, Type.DEPARTEMENT: 2, Type.SERVICE: 3, Type.BUREAU: 4}
    FIXED = ("type", "parent", "site")
    ARTICLES = {
        Type.DIRECTION: "une direction",
        Type.DEPARTEMENT: "un département",
        Type.SERVICE: "un service",
        Type.BUREAU: "un bureau",
    }

    type = models.CharField("type", max_length=20, choices=Type.choices)
    code = models.CharField("code", max_length=20)
    nom = models.CharField("nom", max_length=150)
    parent = models.ForeignKey(
        "self",
        verbose_name="unité parente",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="enfants",
    )
    site = models.ForeignKey(
        Site, verbose_name="site", on_delete=models.PROTECT, related_name="unites"
    )
    date_ouverture = models.DateField("date d'ouverture")
    date_fermeture = models.DateField(
        "date de fermeture",
        null=True,
        blank=True,
        help_text="Premier jour où l'unité n'existe plus.",
    )

    objects = UniteQuerySet.as_manager()

    class Meta:
        verbose_name = "unité organisationnelle"
        verbose_name_plural = "unités organisationnelles"
        ordering = ["code", "date_ouverture"]
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=Q(type="direction", parent__isnull=True)
                | (~Q(type="direction") & Q(parent__isnull=False)),
                name="unite_racine_si_direction",
                violation_error_message=(
                    "Une direction n'a pas d'unité parente ; toute autre unité en a une."
                ),
            ),
            models.CheckConstraint(
                condition=~Q(parent=F("id")),
                name="unite_pas_son_propre_parent",
                violation_error_message="Une unité ne peut pas être sa propre parente.",
            ),
            models.CheckConstraint(
                condition=Q(date_fermeture__isnull=True)
                | Q(date_fermeture__gt=F("date_ouverture")),
                name="unite_fermeture_apres_ouverture",
                violation_error_message=(
                    "La date de fermeture doit être postérieure à la date d'ouverture."
                ),
            ),
            ExclusionConstraint(
                name="unite_code_unique_par_periode",
                expressions=[
                    ("code", RangeOperators.EQUAL),
                    (
                        DateRange("date_ouverture", "date_fermeture", Value("[)")),
                        RangeOperators.OVERLAPS,
                    ),
                ],
                violation_error_message=(
                    "Une autre unité porte déjà ce code sur une partie de cette période."
                ),
            ),
        ]

    def __str__(self):
        return f"{self.code} — {self.nom}"

    @property
    def niveau(self) -> int:
        return self.NIVEAUX[self.type]

    def check_rules(self) -> None:
        """Rules that read other rows (D2, D8, D10, D11). Raises per field, in French."""
        if self.code:
            self.code = self.code.strip().upper()
        check_closing_after_opening(self)
        errors: dict[str, list[str]] = {}

        old = None
        if self.pk is not None:
            old = type(self)._base_manager.filter(pk=self.pk).first()
        if old is not None:
            for name in self.FIXED:
                attname = self._meta.get_field(name).attname
                if getattr(old, attname) != getattr(self, attname):
                    errors.setdefault(name, []).append(
                        "Ne peut pas être modifié : fermez l'unité et ouvrez-en une nouvelle."
                    )
            raise_if(errors)

        start, end = self.date_ouverture, self.date_fermeture

        if self.parent_id is not None and self.type in self.NIVEAUX:
            parent = self.parent
            if parent.niveau >= self.niveau:
                errors.setdefault("parent", []).append(
                    f"{self.ARTICLES[self.type].capitalize()} ne peut pas relever "
                    f"d'{self.ARTICLES[parent.type]} : l'unité parente doit être "
                    "d'un niveau supérieur."
                )
            if start and start < parent.date_ouverture:
                errors.setdefault("date_ouverture", []).append(
                    "L'unité ne peut pas ouvrir avant son unité parente "
                    f"({fr(parent.date_ouverture)})."
                )
            if start and parent.date_fermeture and (end is None or end > parent.date_fermeture):
                errors.setdefault("date_fermeture", []).append(
                    "L'unité doit fermer au plus tard à la fermeture de son unité parente "
                    f"({fr(parent.date_fermeture)})."
                )

        if self.site_id is not None and self.site.date_fermeture is not None:
            closed = self.site.date_fermeture
            if end is None or end > closed:
                errors.setdefault("site", []).append(
                    f"Ce site ferme le {fr(closed)} : "
                    "l'unité doit fermer au plus tard à cette date."
                )

        if self.pk is not None and start:
            children = self.enfants.all()
            late = children.filter(still_open_after(end)) if end else None
            if late is not None and late.exists():
                names = ", ".join(u.code for u in late[:5])
                errors.setdefault("date_fermeture", []).append(
                    f"Des unités rattachées restent ouvertes après cette date : {names}. "
                    "Fermez-les d'abord."
                )
            early = children.filter(date_ouverture__lt=start)
            if early.exists():
                names = ", ".join(u.code for u in early[:5])
                errors.setdefault("date_ouverture", []).append(
                    f"Des unités rattachées ouvrent avant cette date : {names}."
                )

        raise_if(errors)

    def clean(self):
        super().clean()
        self.check_rules()

    def save(self, **kwargs):
        self.check_rules()
        super().save(**kwargs)


def closing_after_opening(name: str) -> models.CheckConstraint:
    """A closing date, when set, is after the opening date."""
    return models.CheckConstraint(
        condition=Q(date_fermeture__isnull=True) | Q(date_fermeture__gt=F("date_ouverture")),
        name=name,
        violation_error_message=CLOSING_AFTER_OPENING,
    )


def unique_per_period(name: str, *keys: str, message: str) -> ExclusionConstraint:
    """No two rows with the same keys over overlapping periods (classification D12)."""
    return ExclusionConstraint(
        name=name,
        expressions=[
            *((key, RangeOperators.EQUAL) for key in keys),
            (
                DateRange("date_ouverture", "date_fermeture", Value("[)")),
                RangeOperators.OVERLAPS,
            ),
        ],
        violation_error_message=message,
    )


def within_parent(row, parent, subject: str, parent_ref: str, errors: dict) -> None:
    """A row cannot open before the row it depends on, nor stay open after it
    (classification D13, document types D8, exit reasons D9)."""
    start, end = row.date_ouverture, row.date_fermeture
    if start < parent.date_ouverture:
        errors.setdefault("date_ouverture", []).append(
            f"{subject} ne peut pas ouvrir avant {parent_ref} ({fr(parent.date_ouverture)})."
        )
    if parent.date_fermeture and (end is None or end > parent.date_fermeture):
        errors.setdefault("date_fermeture", []).append(
            f"{subject} doit fermer au plus tard à la fermeture de "
            f"{parent_ref} ({fr(parent.date_fermeture)})."
        )


class ClassificationQuerySet(BaseQuerySet):
    def ouvertes(self, day: date):
        return self.filter(date_ouverture__lte=day).filter(open_on(day))


class ClassificationRules:
    """Rules shared by catégories, grades and échelons (classification D11, D13, D16).

    Each model names its parent field and its children's related name, and the
    French words its messages need. check_rules() is called by clean() (forms,
    admin) and by save() (scripts), and raises per field.
    """

    PARENT: str | None = None  # foreign key to the parent row
    CHILDREN: str | None = None  # related name of the child rows
    FIXED: tuple[str, ...] = ()  # other fields that never change after creation
    SUBJECT = ""  # "Le grade"
    PARENT_REF = ""  # "sa catégorie"
    CHILDREN_REF = ""  # "Des échelons rattachés"
    CHILDREN_OPEN = "ouverts"  # agrees with CHILDREN_REF: "ouvertes" for feminine nouns
    # Other rows that must close with this one: (related name, CHILDREN_REF, CHILDREN_OPEN).
    OTHER_CHILDREN: tuple[tuple[str, str, str], ...] = ()
    REPLACE = ""  # "fermez le grade et ouvrez-en un nouveau"

    def short_label(self) -> str:
        """How a child row is named in its parent's error messages."""
        return self.code

    def check_rules(self) -> None:
        if getattr(self, "code", None):
            self.code = self.code.strip().upper()
        check_closing_after_opening(self)
        errors: dict[str, list[str]] = {}

        fixed = ((self.PARENT,) if self.PARENT else ()) + self.FIXED
        if fixed and self.pk is not None:
            attnames = {name: self._meta.get_field(name).attname for name in fixed}
            old = type(self)._base_manager.filter(pk=self.pk).values(*attnames.values()).first()
            if old:
                raise_if(
                    {
                        name: [f"Ne peut pas être modifié : {self.REPLACE}."]
                        for name, attname in attnames.items()
                        if old[attname] != getattr(self, attname)
                    }
                )

        start, end = self.date_ouverture, self.date_fermeture
        if start is None:
            raise_if(errors)  # the required field reports itself
            return

        parent_id = getattr(self, f"{self.PARENT}_id") if self.PARENT else None
        if parent_id is not None:
            within_parent(self, getattr(self, self.PARENT), self.SUBJECT, self.PARENT_REF, errors)

        if self.pk is not None:
            children = (
                [(self.CHILDREN, self.CHILDREN_REF, self.CHILDREN_OPEN)] if self.CHILDREN else []
            )
            for related, ref, still_open in children + list(self.OTHER_CHILDREN):
                rows = getattr(self, related).all()
                if end is not None:
                    late = list(rows.filter(still_open_after(end))[:5])
                    if late:
                        names = ", ".join(c.short_label() for c in late)
                        errors.setdefault("date_fermeture", []).append(
                            f"{ref} restent {still_open} après cette date : "
                            f"{names}. Fermez-les d'abord."
                        )
                early = list(rows.filter(date_ouverture__lt=start)[:5])
                if early:
                    names = ", ".join(c.short_label() for c in early)
                    errors.setdefault("date_ouverture", []).append(
                        f"{ref} ouvrent avant cette date : {names}."
                    )

        raise_if(errors)

    def clean(self):
        super().clean()
        self.check_rules()

    def save(self, **kwargs):
        self.check_rules()
        super().save(**kwargs)


class Categorie(ClassificationRules, BaseModel):
    """A catégorie of the grid, such as Cadres de direction (classification D1, D2, D6).

    Open from date_ouverture included to date_fermeture excluded (D9). A higher
    rank is a higher position (D7).
    """

    module = "referentiels"
    CHILDREN = "grades"
    SUBJECT = "La catégorie"
    CHILDREN_REF = "Des grades rattachés"

    code = models.CharField("code", max_length=20)
    nom = models.CharField("nom", max_length=150)
    rang = models.PositiveSmallIntegerField(
        "rang", help_text="Un rang plus élevé désigne une catégorie plus élevée."
    )
    date_ouverture = models.DateField("date d'ouverture")
    date_fermeture = models.DateField(
        "date de fermeture",
        null=True,
        blank=True,
        help_text="Premier jour où la catégorie n'existe plus.",
    )

    objects = ClassificationQuerySet.as_manager()

    class Meta:
        verbose_name = "catégorie"
        verbose_name_plural = "catégories"
        ordering = ["-rang", "date_ouverture"]
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=Q(rang__gt=0),
                name="categorie_rang_positif",
                violation_error_message="Le rang doit être supérieur à zéro.",
            ),
            closing_after_opening("categorie_fermeture_apres_ouverture"),
            unique_per_period(
                "categorie_code_unique_par_periode",
                "code",
                message="Une autre catégorie porte déjà ce code sur une partie de cette période.",
            ),
            unique_per_period(
                "categorie_rang_unique_par_periode",
                "rang",
                message="Une autre catégorie a déjà ce rang sur une partie de cette période.",
            ),
        ]

    def __str__(self):
        return f"{self.code} — {self.nom}"


class Grade(ClassificationRules, BaseModel):
    """A grade within one catégorie (classification D1 to D3, D6, D7).

    Its catégorie never changes (D11). Its code is unique across the whole grid
    at any date (D3); its rank is unique within its catégorie (D6).
    """

    module = "referentiels"
    PARENT = "categorie"
    CHILDREN = "echelons"
    SUBJECT = "Le grade"
    PARENT_REF = "sa catégorie"
    CHILDREN_REF = "Des échelons rattachés"
    REPLACE = "fermez le grade et ouvrez-en un nouveau"

    categorie = models.ForeignKey(
        Categorie, verbose_name="catégorie", on_delete=models.PROTECT, related_name="grades"
    )
    code = models.CharField("code", max_length=20)
    nom = models.CharField("nom", max_length=150)
    rang = models.PositiveSmallIntegerField(
        "rang", help_text="Rang dans la catégorie ; un rang plus élevé désigne un grade plus élevé."
    )
    date_ouverture = models.DateField("date d'ouverture")
    date_fermeture = models.DateField(
        "date de fermeture",
        null=True,
        blank=True,
        help_text="Premier jour où le grade n'existe plus.",
    )

    objects = ClassificationQuerySet.as_manager()

    class Meta:
        verbose_name = "grade"
        verbose_name_plural = "grades"
        ordering = ["-categorie__rang", "-rang", "date_ouverture"]
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=Q(rang__gt=0),
                name="grade_rang_positif",
                violation_error_message="Le rang doit être supérieur à zéro.",
            ),
            closing_after_opening("grade_fermeture_apres_ouverture"),
            unique_per_period(
                "grade_code_unique_par_periode",
                "code",
                message="Un autre grade porte déjà ce code sur une partie de cette période.",
            ),
            unique_per_period(
                "grade_rang_unique_par_periode",
                "categorie",
                "rang",
                message=(
                    "Un autre grade de cette catégorie a déjà ce rang "
                    "sur une partie de cette période."
                ),
            ),
        ]

    def __str__(self):
        return f"{self.code} — {self.nom}"

    @property
    def cle_ordre(self) -> tuple[int, int]:
        """Sort key: a greater key is a higher grade (D7). Used by promotions (3.1)."""
        return (self.categorie.rang, self.rang)


class Echelon(ClassificationRules, BaseModel):
    """A step within one grade, known by its number (classification D1, D4, D5, D8).

    Its grade never changes (D11); it opens and closes within its grade (D10).
    """

    module = "referentiels"
    PARENT = "grade"
    SUBJECT = "L'échelon"
    PARENT_REF = "son grade"
    REPLACE = "fermez l'échelon et ouvrez-en un nouveau"

    grade = models.ForeignKey(
        Grade, verbose_name="grade", on_delete=models.PROTECT, related_name="echelons"
    )
    numero = models.PositiveSmallIntegerField("numéro")
    date_ouverture = models.DateField("date d'ouverture")
    date_fermeture = models.DateField(
        "date de fermeture",
        null=True,
        blank=True,
        help_text="Premier jour où l'échelon n'existe plus.",
    )

    objects = ClassificationQuerySet.as_manager()

    class Meta:
        verbose_name = "échelon"
        verbose_name_plural = "échelons"
        ordering = [
            "-grade__categorie__rang",
            "-grade__rang",
            "grade__date_ouverture",
            "numero",
            "date_ouverture",
        ]
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=Q(numero__gt=0),
                name="echelon_numero_positif",
                violation_error_message="Le numéro doit être supérieur à zéro.",
            ),
            closing_after_opening("echelon_fermeture_apres_ouverture"),
            unique_per_period(
                "echelon_numero_unique_par_periode",
                "grade",
                "numero",
                message=(
                    "Ce grade a déjà un échelon de ce numéro sur une partie de cette période."
                ),
            ),
        ]

    def __str__(self):
        grade = self.grade.code if self.grade_id else "?"
        return f"{grade} — Échelon {self.numero}"

    @property
    def libelle(self) -> str:
        return str(self)

    def short_label(self) -> str:
        return f"échelon {self.numero}"


class FlatListRules:
    """Rules of the flat, dated lists: fonctions and contract types (fonctions D9,
    contract types D10). The code is saved in capitals; a closing date on or
    before the opening date is refused on its field (fonctions D25)."""

    def __str__(self):
        return f"{self.code} — {self.nom}"

    def normalise(self) -> None:
        if self.code:
            self.code = self.code.strip().upper()

    def clean(self):
        super().clean()
        self.normalise()
        check_closing_after_opening(self)

    def save(self, **kwargs):
        self.normalise()
        super().save(**kwargs)


class NiveauHierarchique(models.IntegerChoices):
    """A function's level in the validation circuit, highest first (validation workflow D1,
    Q23). An entry goes to the nearest holder of a higher level; the frontend mirrors this."""

    DIRECTEUR = 4, "Directeur"
    CHEF_SERVICE = 3, "Chef de service"
    CHEF_BUREAU = 2, "Chef de bureau"
    ATTACHE_BUREAU = 1, "Attaché de bureau"


class Fonction(FlatListRules, BaseModel):
    """A job function, such as Chef de service or Juriste (fonctions D1, D2).

    Open from date_ouverture included to date_fermeture excluded (D5). A rename
    closes the row and opens a successor, which may keep the code (D6).
    """

    module = "referentiels"

    class Nature(models.TextChoices):
        RESPONSABILITE = "responsabilite", "Responsabilité"
        EXECUTION = "execution", "Exécution"

    code = models.CharField("code", max_length=20)
    nom = models.CharField("nom", max_length=150)
    nature = models.CharField(
        "nature",
        max_length=20,
        choices=Nature.choices,
        help_text="Responsabilité : le titulaire dirige une unité ou une équipe.",
    )
    niveau_hierarchique = models.PositiveSmallIntegerField(
        "niveau hiérarchique",
        choices=NiveauHierarchique.choices,
        null=True,
        blank=True,
        help_text=(
            "Place du titulaire dans le circuit de validation. Sans niveau, la fonction compte "
            "comme attaché de bureau : elle ne valide rien."
        ),
    )  # validation workflow D1
    date_ouverture = models.DateField("date d'ouverture")
    date_fermeture = models.DateField(
        "date de fermeture",
        null=True,
        blank=True,
        help_text="Premier jour où la fonction n'existe plus.",
    )

    objects = ClassificationQuerySet.as_manager()

    class Meta:
        verbose_name = "fonction"
        verbose_name_plural = "fonctions"
        # "responsabilite" sorts after "execution": descending puts it first (D4).
        ordering = ["-nature", "nom", "date_ouverture"]
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=Q(nature__in=["responsabilite", "execution"]),
                name="fonction_nature_valide",
                violation_error_message="Nature inconnue.",
            ),
            models.CheckConstraint(
                condition=Q(niveau_hierarchique__isnull=True)
                | Q(niveau_hierarchique__in=NiveauHierarchique.values),
                name="fonction_niveau_valide",
                violation_error_message="Niveau hiérarchique inconnu.",
            ),
            closing_after_opening("fonction_fermeture_apres_ouverture"),
            unique_per_period(
                "fonction_code_unique_par_periode",
                "code",
                message="Une autre fonction porte déjà ce code sur une partie de cette période.",
            ),
        ]


class TypeContrat(FlatListRules, BaseModel):
    """A contract type, such as CDI or Stage (contract types D1, D2).

    The two flags tell phase 2.3 whether a contract of this type must have an end
    date and whether it may have a probation period. Open from date_ouverture
    included to date_fermeture excluded (D6); changing a flag closes the type and
    opens a successor (D7).
    """

    module = "referentiels"

    code = models.CharField("code", max_length=20)
    nom = models.CharField("nom", max_length=150)
    duree_determinee = models.BooleanField(
        "durée déterminée", help_text="Un contrat de ce type doit avoir une date de fin."
    )
    periode_essai = models.BooleanField(
        "période d'essai",
        help_text="Un contrat de ce type peut comporter une période d'essai.",
    )
    date_ouverture = models.DateField("date d'ouverture")
    date_fermeture = models.DateField(
        "date de fermeture",
        null=True,
        blank=True,
        help_text="Premier jour où le type n'existe plus.",
    )

    objects = ClassificationQuerySet.as_manager()

    class Meta:
        verbose_name = "type de contrat"
        verbose_name_plural = "types de contrat"
        ordering = ["nom", "date_ouverture"]
        default_permissions = NO_DELETE
        constraints = [
            closing_after_opening("typecontrat_fermeture_apres_ouverture"),
            unique_per_period(
                "typecontrat_code_unique_par_periode",
                "code",
                message=(
                    "Un autre type de contrat porte déjà ce code sur une partie de cette période."
                ),
            ),
        ]


class TypeDocument(ClassificationRules, BaseModel):
    """A kind of supporting document, such as Acte de naissance (document types D1).

    Open from date_ouverture included to date_fermeture excluded (D7). Its
    requirements stay within its period (D8).
    """

    module = "referentiels"
    CHILDREN = "pieces_requises"
    SUBJECT = "Le type de pièce"
    CHILDREN_REF = "Des pièces exigées"
    CHILDREN_OPEN = "ouvertes"
    OTHER_CHILDREN = (
        ("motifs_sortie", "Des motifs de sortie", "ouverts"),
        ("types_suspension", "Des types de suspension", "ouverts"),
    )

    code = models.CharField("code", max_length=20)
    nom = models.CharField("nom", max_length=150)
    # Confidential documents are read only by members of the groups below
    # (document storage D13, D14).
    confidentiel = models.BooleanField(
        "confidentiel",
        default=False,
        help_text="Les pièces de ce type ne sont lues que par les profils autorisés.",
    )
    groupes_autorises = models.ManyToManyField(
        "auth.Group",
        verbose_name="profils autorisés",
        blank=True,
        related_name="+",
        help_text="Profils qui lisent les pièces de ce type, s'il est confidentiel.",
    )
    date_ouverture = models.DateField("date d'ouverture")
    date_fermeture = models.DateField(
        "date de fermeture",
        null=True,
        blank=True,
        help_text="Premier jour où le type n'existe plus.",
    )

    objects = ClassificationQuerySet.as_manager()

    class Meta:
        verbose_name = "type de pièce"
        verbose_name_plural = "types de pièce"
        ordering = ["nom", "date_ouverture"]
        default_permissions = NO_DELETE
        constraints = [
            closing_after_opening("typedocument_fermeture_apres_ouverture"),
            unique_per_period(
                "typedocument_code_unique_par_periode",
                "code",
                message=(
                    "Un autre type de pièce porte déjà ce code sur une partie de cette période."
                ),
            ),
        ]

    def __str__(self):
        return f"{self.code} — {self.nom}"

    @staticmethod
    def check_groupes(confidentiel: bool, groupes) -> dict[str, list[str]]:
        """A confidential type names at least one group (document storage D13).

        A many-to-many value is saved after its row, so forms and the API call this
        with the submitted groups; there is no database constraint.
        """
        if confidentiel and not list(groupes):
            return {"groupes_autorises": [GROUPES_REQUIS]}
        return {}

    def set_groupes(self, groupes, auteur=None) -> None:
        """Replace the allowed groups, with an audit entry of what was added and removed."""
        from apps.audit import service

        before = service.m2m_snapshot(self, ["groupes_autorises"])
        self.groupes_autorises.set(groupes)
        after = service.m2m_snapshot(self, ["groupes_autorises"])
        service.record(
            self,
            service.Action.MODIFICATION,
            service.m2m_changes(type(self), before, after),
            module=self.module,
            auteur=auteur,
        )

    def lisible_par(self, user) -> bool:
        """Whether a user reads the documents of this type (document storage D14)."""
        if not self.confidentiel or user.is_superuser:
            return True
        return self.groupes_autorises.filter(user=user).exists()


GROUPES_REQUIS = "Une pièce confidentielle doit être réservée à au moins un profil."


class Evenement(models.TextChoices):
    """Event kinds that rest on a document, in the order of the agent's life (document
    types D2). The screen lists them in this order; the frontend mirrors this list."""

    ENGAGEMENT = "engagement", "Engagement"
    # Documents on events D11: a later contract, a classification keeping its grade.
    RENOUVELLEMENT = "renouvellement", "Renouvellement de contrat"
    AVANCEMENT = "avancement", "Avancement d'échelon"
    PROMOTION = "promotion", "Promotion"
    MUTATION = "mutation", "Mutation ou changement de fonction"
    DETACHEMENT = "detachement", "Détachement"
    DISPONIBILITE = "disponibilite", "Mise en disponibilité"
    REPRISE = "reprise", "Reprise de service"
    INTERIM = "interim", "Intérim"
    SANCTION = "sanction", "Sanction"
    DISTINCTION = "distinction", "Distinction"
    SORTIE = "sortie", "Sortie"
    ABSENCE = "absence", "Absence"  # absences D1
    MARIAGE = "mariage", "Mariage"
    NAISSANCE = "naissance", "Naissance"
    FIN_DEPENDANCE = "fin_dependance", "Fin de qualité de dépendant"
    FORMATION = "formation", "Formation"


class PieceRequise(ClassificationRules, BaseModel):
    """A document type an event kind requires, mandatory or optional (document types
    D1 to D4).

    The event kinds are fixed in code (D2); which documents each needs is data. A
    requirement lies within its type's period (D8); its event and type never change
    (D9).
    """

    module = "referentiels"
    PARENT = "type_document"
    FIXED = ("evenement",)
    SUBJECT = "La pièce exigée"
    PARENT_REF = "son type de pièce"
    REPLACE = "fermez la pièce exigée et ouvrez-en une nouvelle"

    Evenement = Evenement

    evenement = models.CharField("événement", max_length=20, choices=Evenement.choices)
    type_document = models.ForeignKey(
        TypeDocument,
        verbose_name="type de pièce",
        on_delete=models.PROTECT,
        related_name="pieces_requises",
    )
    obligatoire = models.BooleanField(
        "obligatoire",
        help_text="Une pièce obligatoire manquante bloque la validation de l'événement.",
    )
    date_ouverture = models.DateField("date d'ouverture")
    date_fermeture = models.DateField(
        "date de fermeture",
        null=True,
        blank=True,
        help_text="Premier jour où la pièce n'est plus exigée.",
    )

    objects = ClassificationQuerySet.as_manager()

    class Meta:
        verbose_name = "pièce exigée"
        verbose_name_plural = "pièces exigées"
        # The event in the order of D2, mandatory first, then the document's name (D6).
        ordering = [
            Case(
                *(
                    When(evenement=value, then=Value(position))
                    for position, value in enumerate(Evenement.values)
                ),
                output_field=IntegerField(),
            ),
            "-obligatoire",
            "type_document__nom",
            "date_ouverture",
        ]
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=Q(evenement__in=Evenement.values),
                name="piecerequise_evenement_valide",
                violation_error_message="Événement inconnu.",
            ),
            closing_after_opening("piecerequise_fermeture_apres_ouverture"),
            unique_per_period(
                "piecerequise_unique_par_periode",
                "evenement",
                "type_document",
                message=(
                    "Cet événement exige déjà ce type de pièce sur une partie de cette période."
                ),
            ),
        ]

    def __str__(self):
        code = self.type_document.code if self.type_document_id else "?"
        nature = "obligatoire" if self.obligatoire else "facultative"
        return f"{self.get_evenement_display()} — {code} ({nature})"

    def short_label(self) -> str:
        return self.get_evenement_display().lower()


RETRAITE_ET_DECES = "Un motif ne peut pas être à la fois une retraite et un décès."
AUCUNE_POPULATION = "Cochez au moins une population : agents, stagiaires ou consultants."


DUREE_NULLE = (
    "La durée maximale doit être d'au moins un mois ; laissez vide si la décision la fixe."
)


class DocumentRules(FlatListRules):
    """Flat lists whose rows rest on a document type: exit reasons and suspension
    types (exit reasons D9, D12). A row stays within its document type's period."""

    SUBJECT = ""  # "Le motif de sortie"

    def short_label(self) -> str:
        return self.code

    def check_document(self) -> None:
        if self.date_ouverture is None or self.type_document_id is None:
            return  # the required fields report themselves
        errors: dict[str, list[str]] = {}
        within_parent(self, self.type_document, self.SUBJECT, "son type de pièce", errors)
        raise_if(errors)

    def clean(self):
        super().clean()
        self.check_document()

    def save(self, **kwargs):
        check_closing_after_opening(self)
        self.check_document()
        super().save(**kwargs)


class MotifSortie(DocumentRules, BaseModel):
    """Why an agent leaves for good, such as Démission (exit reasons D1, D2, D4).

    Phase 3.6 records an exit with one of these reasons and requires its document;
    the flags tell later phases which reasons are retirements and deaths. A reason
    whose rules change is closed and a successor opened (D8). The population flags say
    who may leave for this reason from now on; they change nothing recorded, so they
    are corrected in place (exit reasons 3.9, D1 to D3).
    """

    module = "referentiels"
    SUBJECT = "Le motif de sortie"

    code = models.CharField("code", max_length=20)
    nom = models.CharField("nom", max_length=150)
    type_document = models.ForeignKey(
        TypeDocument,
        verbose_name="pièce exigée",
        on_delete=models.PROTECT,
        related_name="motifs_sortie",
        help_text="La pièce sur laquelle repose la sortie.",
    )
    retraite = models.BooleanField(
        "retraite",
        default=False,
        help_text="Compté dans les prévisions et alertes de départ à la retraite.",
    )
    deces = models.BooleanField(
        "décès",
        default=False,
        help_text="La sortie profite aux ayants droit, identifiés parmi les dépendants.",
    )
    agents = models.BooleanField(
        "agents", default=True, help_text="Le motif s'applique à la sortie d'un agent."
    )
    stagiaires = models.BooleanField(
        "stagiaires", default=False, help_text="Le motif s'applique à la fin d'un stagiaire."
    )
    consultants = models.BooleanField(
        "consultants", default=False, help_text="Le motif s'applique à la fin d'un consultant."
    )
    date_ouverture = models.DateField("date d'ouverture")
    date_fermeture = models.DateField(
        "date de fermeture",
        null=True,
        blank=True,
        help_text="Premier jour où le motif n'existe plus.",
    )

    objects = ClassificationQuerySet.as_manager()

    class Meta:
        verbose_name = "motif de sortie"
        verbose_name_plural = "motifs de sortie"
        ordering = ["nom", "date_ouverture"]
        default_permissions = NO_DELETE
        constraints = [
            closing_after_opening("motifsortie_fermeture_apres_ouverture"),
            unique_per_period(
                "motifsortie_code_unique_par_periode",
                "code",
                message=(
                    "Un autre motif de sortie porte déjà ce code sur une partie de cette période."
                ),
            ),
            models.CheckConstraint(
                condition=~Q(retraite=True, deces=True),
                name="motifsortie_retraite_ou_deces",
                violation_error_message=RETRAITE_ET_DECES,
            ),
            models.CheckConstraint(
                condition=Q(agents=True) | Q(stagiaires=True) | Q(consultants=True),
                name="motifsortie_au_moins_une_population",
                violation_error_message=AUCUNE_POPULATION,
            ),
        ]

    def clean(self):
        errors: dict[str, list[str]] = {}
        if self.retraite and self.deces:
            errors["deces"] = [RETRAITE_ET_DECES]
        if not (self.agents or self.stagiaires or self.consultants):
            errors["agents"] = [AUCUNE_POPULATION]
        if errors:
            raise ValidationError(errors)
        super().clean()


class GenreSuspension(models.TextChoices):
    """What a suspension type is, with the Evenement value it records (suspensions D2)."""

    DISPONIBILITE = "disponibilite", "Mise en disponibilité"
    DETACHEMENT = "detachement", "Détachement"


GENRE_FIXE = (
    "Des suspensions de ce type sont déjà enregistrées : sa nature ne peut plus changer. "
    "Fermez-le et ouvrez un nouveau type."
)


class TypeSuspension(DocumentRules, BaseModel):
    """A position that suspends a career without ending it, such as Détachement
    (exit reasons D1, D3, D4).

    Phase 3.4 records suspensions of this type, enforcing the maximum length and
    renewals; phase 3.5 counts their periods toward seniority when the flag is on.
    A type whose rules change is closed and a successor opened (D8).
    """

    module = "referentiels"
    SUBJECT = "Le type de suspension"

    code = models.CharField("code", max_length=20)
    nom = models.CharField("nom", max_length=150)
    evenement = models.CharField(
        "nature",
        max_length=20,
        choices=GenreSuspension.choices,
        help_text="Mise en disponibilité ou détachement : l'événement et le statut de l'agent.",
    )  # suspensions D2
    type_document = models.ForeignKey(
        TypeDocument,
        verbose_name="pièce exigée",
        on_delete=models.PROTECT,
        related_name="types_suspension",
        help_text="La pièce sur laquelle repose la suspension.",
    )
    compte_anciennete = models.BooleanField(
        "compte dans l'ancienneté",
        help_text="La période compte dans l'ancienneté et dans les 30 ans de carrière.",
    )
    duree_max_mois = models.PositiveSmallIntegerField(
        "durée maximale (mois)",
        null=True,
        blank=True,
        help_text="Durée la plus longue d'une période. Vide : fixée par la décision.",
    )
    renouvellements_max = models.PositiveSmallIntegerField(
        "renouvellements maximum",
        null=True,
        blank=True,
        help_text="Nombre de renouvellements permis. Vide : sans limite.",
    )
    date_ouverture = models.DateField("date d'ouverture")
    date_fermeture = models.DateField(
        "date de fermeture",
        null=True,
        blank=True,
        help_text="Premier jour où le type n'existe plus.",
    )

    objects = ClassificationQuerySet.as_manager()

    class Meta:
        verbose_name = "type de suspension"
        verbose_name_plural = "types de suspension"
        ordering = ["nom", "date_ouverture"]
        default_permissions = NO_DELETE
        constraints = [
            closing_after_opening("typesuspension_fermeture_apres_ouverture"),
            unique_per_period(
                "typesuspension_code_unique_par_periode",
                "code",
                message=(
                    "Un autre type de suspension porte déjà ce code sur une partie de cette "
                    "période."
                ),
            ),
            models.CheckConstraint(
                condition=Q(duree_max_mois__isnull=True) | Q(duree_max_mois__gt=0),
                name="typesuspension_duree_positive",
                violation_error_message=DUREE_NULLE,
            ),
            models.CheckConstraint(
                condition=Q(renouvellements_max__isnull=True) | Q(renouvellements_max__gte=0),
                name="typesuspension_renouvellements_positifs",
                violation_error_message="Le nombre de renouvellements ne peut pas être négatif.",
            ),
            models.CheckConstraint(
                condition=Q(evenement__in=GenreSuspension.values),
                name="typesuspension_evenement_valide",
                violation_error_message="Nature de suspension inconnue.",
            ),
        ]

    def check_genre(self) -> None:
        """A used type keeps its kind (suspensions D2)."""
        if self.pk is None:
            return
        old = TypeSuspension._base_manager.filter(pk=self.pk).values_list("evenement", flat=True)
        if old.first() not in (None, self.evenement) and self.suspensions.exists():
            raise ValidationError({"evenement": [GENRE_FIXE]})

    def clean(self):
        if self.duree_max_mois == 0:
            raise ValidationError({"duree_max_mois": [DUREE_NULLE]})
        super().clean()
        self.check_genre()

    def save(self, **kwargs):
        self.check_genre()
        super().save(**kwargs)


REGLE_FIXE = (
    "Des {objets} de ce type sont déjà enregistrées : {regle} ne peut plus changer. "
    "Fermez-le et ouvrez un nouveau type."
)


class RegleFixeMixin:
    """A used type keeps the rules its records follow (sanctions D6, as suspensions D2):
    REGLES_FIXES maps each such field to its label in the message."""

    REGLES_FIXES: dict[str, str] = {}
    OBJETS = ""
    RELATION = ""
    MESSAGE = REGLE_FIXE

    def check_regles(self) -> None:
        if self.pk is None:
            return
        old = type(self)._base_manager.filter(pk=self.pk).values(*self.REGLES_FIXES).first()
        changed = [f for f in self.REGLES_FIXES if old and old[f] != getattr(self, f)]
        if changed and (message := self.message_regle()):
            raise ValidationError({
                f.removesuffix("_id"): [
                    message.format(objets=self.OBJETS, regle=self.REGLES_FIXES[f])
                ]
                for f in changed
            })  # fmt: skip

    def message_regle(self) -> str:
        """Why the rules are fixed now, or "" while nothing uses them."""
        # The records may come in a later phase (absence types D7): no relation, nothing used.
        records = getattr(self, self.RELATION, None)
        return self.MESSAGE if records is not None and records.exists() else ""

    def clean(self):
        super().clean()
        self.check_regles()

    def save(self, **kwargs):
        self.check_regles()
        super().save(**kwargs)


class TypeSanction(RegleFixeMixin, DocumentRules, BaseModel):
    """A disciplinary sanction, such as Blâme (sanctions and distinctions D1 to D3).

    Phase 3.8 records sanctions of this type: `retenue` asks for a deduction from salary
    (a rate and a number of months), `datee` for start and end dates (a mise à pied).
    Milestone 6 applies the deduction. A type whose rules change is closed and a
    successor opened.
    """

    module = "referentiels"
    SUBJECT = "Le type de sanction"
    REGLES_FIXES = {"retenue": "la retenue", "datee": "la période"}
    OBJETS = "sanctions"
    RELATION = "sanctions"

    code = models.CharField("code", max_length=20)
    nom = models.CharField("nom", max_length=150)
    type_document = models.ForeignKey(
        TypeDocument,
        verbose_name="pièce exigée",
        on_delete=models.PROTECT,
        related_name="types_sanction",
        help_text="La pièce sur laquelle repose la sanction.",
    )
    retenue = models.BooleanField(
        "retenue sur traitement",
        default=False,
        help_text="La sanction retient une part du salaire pendant quelques mois.",
    )
    datee = models.BooleanField(
        "avec période",
        default=False,
        help_text="La sanction court d'une date de début à une date de fin (mise à pied).",
    )
    date_ouverture = models.DateField("date d'ouverture")
    date_fermeture = models.DateField(
        "date de fermeture",
        null=True,
        blank=True,
        help_text="Premier jour où le type n'existe plus.",
    )

    objects = ClassificationQuerySet.as_manager()

    class Meta:
        verbose_name = "type de sanction"
        verbose_name_plural = "types de sanction"
        ordering = ["nom", "date_ouverture"]
        default_permissions = NO_DELETE
        constraints = [
            closing_after_opening("typesanction_fermeture_apres_ouverture"),
            unique_per_period(
                "typesanction_code_unique_par_periode",
                "code",
                message=(
                    "Un autre type de sanction porte déjà ce code sur une partie de cette période."
                ),
            ),
        ]


class TypeDistinction(RegleFixeMixin, DocumentRules, BaseModel):
    """A distinction, such as Lettre de félicitations (sanctions and distinctions D1 to
    D3). `montant` asks for a one-off amount, which Milestone 6 pays."""

    module = "referentiels"
    SUBJECT = "Le type de distinction"
    REGLES_FIXES = {"montant": "le montant"}
    OBJETS = "distinctions"
    RELATION = "distinctions"

    code = models.CharField("code", max_length=20)
    nom = models.CharField("nom", max_length=150)
    type_document = models.ForeignKey(
        TypeDocument,
        verbose_name="pièce exigée",
        on_delete=models.PROTECT,
        related_name="types_distinction",
        help_text="La pièce sur laquelle repose la distinction.",
    )
    montant = models.BooleanField(
        "avec montant",
        default=False,
        help_text="La distinction s'accompagne d'une somme versée une fois.",
    )
    date_ouverture = models.DateField("date d'ouverture")
    date_fermeture = models.DateField(
        "date de fermeture",
        null=True,
        blank=True,
        help_text="Premier jour où le type n'existe plus.",
    )

    objects = ClassificationQuerySet.as_manager()

    class Meta:
        verbose_name = "type de distinction"
        verbose_name_plural = "types de distinction"
        ordering = ["nom", "date_ouverture"]
        default_permissions = NO_DELETE
        constraints = [
            closing_after_opening("typedistinction_fermeture_apres_ouverture"),
            unique_per_period(
                "typedistinction_code_unique_par_periode",
                "code",
                message=(
                    "Un autre type de distinction porte déjà ce code sur une partie de cette "
                    "période."
                ),
            ),
        ]


class EffetPaie(models.TextChoices):
    """What an absence does to pay (absence types D2); Milestone 6 applies it."""

    REMUNEREE = "remuneree", "Rémunérée"
    TRANSPORT_RETENU = "transport_retenu", "Transport non versé"
    RETENUE_SALAIRE = "retenue_salaire", "Retenue sur salaire"
    NON_REMUNEREE = "non_remuneree", "Non rémunérée"


class UniteDuree(models.TextChoices):
    JOURS = "jours", "jours"
    MOIS = "mois", "mois"


class NatureAbsence(models.TextChoices):
    """The absences with rules of their own (maternity and sickness D1)."""

    ORDINAIRE = "ordinaire", "Ordinaire"
    MALADIE = "maladie", "Maladie"
    MATERNITE = "maternite", "Maternité"


DUREE_SANS_UNITE = "Indiquez l'unité de la durée maximale : jours ou mois."
UNITE_SANS_DUREE = "Indiquez la durée maximale, ou laissez l'unité vide."
DUREE_MIN = "La durée maximale doit être d'au moins 1 ; laissez vide s'il n'y en a pas."
CONGE_NON_REMUNERE = "Un type qui compte sur le congé annuel doit être « Rémunérée »."
NATURE_SANS_DUREE = "Un type de nature « Maladie » ou « Maternité » porte une durée maximale."
NATURE_CONGE = "Un type de nature « Maladie » ou « Maternité » ne compte pas sur le congé annuel."


class TypeAbsence(RegleFixeMixin, DocumentRules, BaseModel):
    """A kind of absence or leave, such as Maladie (absence types D1 to D7).

    It says what the absence does to pay (`effet_paie`, applied by Milestone 6), the piece
    an entry must carry, its longest duration, whether the days come off the annual leave
    balance (phase 5.3) and whether entries are validated (phase 5.2). Once absences use
    it, these rules no longer change: it is closed and a successor opened.
    """

    module = "referentiels"
    SUBJECT = "Le type d'absence"
    REGLES_FIXES = {
        "effet_paie": "l'effet sur la paie",
        "duree_max": "la durée maximale",
        "unite_duree": "la durée maximale",
        "compte_conge": "le décompte du congé",
        "avec_validation": "la validation",
        "type_document_id": "la pièce exigée",  # absences D8
        "nature": "la nature",  # maternity and sickness D1
    }
    OBJETS = "absences"
    RELATION = "absences"

    code = models.CharField("code", max_length=20)
    nom = models.CharField("nom", max_length=150)
    effet_paie = models.CharField(
        "effet sur la paie",
        max_length=20,
        choices=EffetPaie.choices,
        default=EffetPaie.REMUNEREE,
        help_text="Ce que les jours d'absence changent à la paie.",
    )
    nature = models.CharField(
        "nature",
        max_length=10,
        choices=NatureAbsence.choices,
        default=NatureAbsence.ORDINAIRE,
        help_text=(
            "Maladie : les jours s'ajoutent sur 12 mois. Maternité : SyRH fixe le dernier jour."
        ),
    )
    type_document = models.ForeignKey(
        TypeDocument,
        verbose_name="pièce exigée",
        on_delete=models.PROTECT,
        related_name="types_absence",
        null=True,
        blank=True,
        help_text="La pièce justificative qu'une absence de ce type doit porter, s'il y en a une.",
    )
    duree_max = models.PositiveSmallIntegerField(
        "durée maximale",
        null=True,
        blank=True,
        validators=[MinValueValidator(1, DUREE_MIN)],
        help_text="Au-delà, l'absence est refusée ; vide s'il n'y a pas de limite.",
    )
    unite_duree = models.CharField(
        "unité de la durée", max_length=5, choices=UniteDuree.choices, blank=True
    )
    compte_conge = models.BooleanField(
        "compte sur le congé annuel",
        default=False,
        help_text="Les jours pris sont retirés du solde de congé annuel.",
    )
    avec_validation = models.BooleanField(
        "avec validation",
        default=True,
        help_text="Les absences de ce type passent par le circuit de validation.",
    )
    # Attendance report D6, D7: not a fixed rule, it changes no absence and no pay.
    compte_absenteisme = models.BooleanField(
        "compte dans l'absentéisme",
        default=False,
        help_text="Les jours d'absence entrent dans le taux d'absentéisme, mois passés compris.",
    )
    date_ouverture = models.DateField("date d'ouverture")
    date_fermeture = models.DateField(
        "date de fermeture",
        null=True,
        blank=True,
        help_text="Premier jour où le type n'existe plus.",
    )

    objects = ClassificationQuerySet.as_manager()

    class Meta:
        verbose_name = "type d'absence"
        verbose_name_plural = "types d'absence"
        ordering = ["nom", "date_ouverture"]
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=Q(effet_paie__in=EffetPaie.values),
                name="typeabsence_effet_valide",
                violation_error_message="Effet sur la paie inconnu.",
            ),
            models.CheckConstraint(
                condition=Q(duree_max__isnull=True, unite_duree="")
                | (Q(duree_max__gte=1) & Q(unite_duree__in=UniteDuree.values)),
                name="typeabsence_duree_avec_unite",
                violation_error_message=DUREE_SANS_UNITE,
            ),
            models.CheckConstraint(
                condition=Q(compte_conge=False) | Q(effet_paie=EffetPaie.REMUNEREE),
                name="typeabsence_conge_remunere",
                violation_error_message=CONGE_NON_REMUNERE,
            ),
            models.CheckConstraint(
                condition=Q(nature=NatureAbsence.ORDINAIRE)
                | Q(
                    nature__in=[NatureAbsence.MALADIE, NatureAbsence.MATERNITE],
                    duree_max__isnull=False,
                    compte_conge=False,
                ),
                name="typeabsence_nature_avec_duree",
                violation_error_message=NATURE_SANS_DUREE,
            ),
            closing_after_opening("typeabsence_fermeture_apres_ouverture"),
            unique_per_period(
                "typeabsence_code_unique_par_periode",
                "code",
                message=(
                    "Un autre type d'absence porte déjà ce code sur une partie de cette période."
                ),
            ),
        ]

    def check_absence(self) -> None:
        """The duration with its unit, a leave type paid (D5, D6), on their fields."""
        errors: dict[str, list[str]] = {}
        if self.duree_max is not None and not self.unite_duree:
            errors["unite_duree"] = [DUREE_SANS_UNITE]
        if self.duree_max is None and self.unite_duree:
            errors["duree_max"] = [UNITE_SANS_DUREE]
        if self.compte_conge and self.effet_paie != EffetPaie.REMUNEREE:
            errors["compte_conge"] = [CONGE_NON_REMUNERE]
        if self.nature != NatureAbsence.ORDINAIRE:
            if self.duree_max is None:
                errors.setdefault("duree_max", []).append(NATURE_SANS_DUREE)
            if self.compte_conge:
                errors.setdefault("compte_conge", []).append(NATURE_CONGE)
        raise_if(errors)

    def clean(self):
        super().clean()
        self.check_absence()

    def save(self, **kwargs):
        self.check_absence()
        super().save(**kwargs)


SWIFT_PATTERN = r"^[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}([A-Z0-9]{3})?$"
SWIFT_INVALIDE = (
    "Code SWIFT/BIC invalide : 8 ou 11 caractères, soit 4 lettres pour la banque, 2 pour le "
    "pays, 2 lettres ou chiffres pour la ville, et éventuellement 3 pour l'agence."
)


class Banque(FlatListRules, BaseModel):
    """A bank agents are paid through, such as one of Kinshasa's commercial banks (banks D1, D2).

    Phase 2.5 attaches each agent's account to one of these; the transfer file
    template waits for Q16 (D3). A renamed or merged bank is closed and a
    successor opened (D7).
    """

    module = "referentiels"

    code = models.CharField("code", max_length=20)
    nom = models.CharField("nom", max_length=150)
    swift = models.CharField(
        "code SWIFT/BIC",
        max_length=11,
        blank=True,
        help_text="8 ou 11 caractères, par exemple ABCDCDKI. Facultatif.",
    )
    date_ouverture = models.DateField("date d'ouverture")
    date_fermeture = models.DateField(
        "date de fermeture",
        null=True,
        blank=True,
        help_text="Premier jour où la banque n'existe plus.",
    )

    objects = ClassificationQuerySet.as_manager()

    class Meta:
        verbose_name = "banque"
        verbose_name_plural = "banques"
        ordering = ["nom", "date_ouverture"]
        default_permissions = NO_DELETE
        constraints = [
            closing_after_opening("banque_fermeture_apres_ouverture"),
            unique_per_period(
                "banque_code_unique_par_periode",
                "code",
                message="Une autre banque porte déjà ce code sur une partie de cette période.",
            ),
            models.CheckConstraint(
                condition=Q(swift="") | Q(swift__regex=SWIFT_PATTERN),
                name="banque_swift_valide",
                violation_error_message=SWIFT_INVALIDE,
            ),
        ]

    def normalise(self) -> None:
        super().normalise()
        self.swift = (self.swift or "").strip().upper()

    def clean(self):
        super().clean()
        if self.swift and not re.fullmatch(SWIFT_PATTERN, self.swift):
            raise ValidationError({"swift": [SWIFT_INVALIDE]})


class TypeStage(FlatListRules, BaseModel):
    """A kind of internship, such as « Stage académique » (interns D3)."""

    module = "referentiels"

    code = models.CharField("code", max_length=20)
    nom = models.CharField("nom", max_length=150)
    date_ouverture = models.DateField("date d'ouverture")
    date_fermeture = models.DateField(
        "date de fermeture",
        null=True,
        blank=True,
        help_text="Premier jour où le type n'existe plus.",
    )

    objects = ClassificationQuerySet.as_manager()

    class Meta:
        verbose_name = "type de stage"
        verbose_name_plural = "types de stage"
        ordering = ["nom", "date_ouverture"]
        default_permissions = NO_DELETE
        constraints = [
            closing_after_opening("typestage_fermeture_apres_ouverture"),
            unique_per_period(
                "typestage_code_unique_par_periode",
                "code",
                message="Un autre type porte déjà ce code sur une partie de cette période.",
            ),
        ]


MOIS = [
    (1, "janvier"), (2, "février"), (3, "mars"), (4, "avril"), (5, "mai"), (6, "juin"),
    (7, "juillet"), (8, "août"), (9, "septembre"), (10, "octobre"), (11, "novembre"),
    (12, "décembre"),
]  # fmt: skip
FERIE_DATE_INVALIDE = "Ce jour n'existe pas dans ce mois."
FERIE_EN_DOUBLE = "Un autre jour férié tombe déjà ce jour-là sur une partie de cette période."


class JourFerieQuerySet(ClassificationQuerySet):
    def dates(self, debut: date, fin: date) -> set[date]:
        """The holiday dates from debut to fin included, each holiday counted on the days it
        is open (annual leave D1, D3)."""
        return set(self.noms(debut, fin))

    def noms(self, debut: date, fin: date) -> dict[date, str]:
        """The holidays from debut to fin included, by date, with their name (D16)."""
        jours: dict[date, str] = {}
        rows = self.filter(date_ouverture__lte=fin).filter(
            Q(date_fermeture__isnull=True) | Q(date_fermeture__gt=debut)
        )
        for row in rows:
            for annee in range(debut.year, fin.year + 1):
                if row.annee and row.annee != annee:
                    continue
                try:
                    jour = date(annee, row.mois, row.jour)
                except ValueError:  # 29 February in a common year
                    continue
                if debut <= jour <= fin and row.ouvert_le(jour):
                    jours[jour] = row.nom
        return jours


class JourFerie(BaseModel):
    """A public holiday, such as 30 June (annual leave D1, D2).

    Without a year it comes back every year; with one it falls on that date only (a
    moveable or one-off holiday). Dated like the other reference data: a holiday created
    or abolished by law keeps the past right. Leave days skip it (D3).
    """

    module = "referentiels"

    nom = models.CharField("nom", max_length=150)
    jour = models.PositiveSmallIntegerField(
        "jour", validators=[MinValueValidator(1), MaxValueValidator(31)]
    )
    mois = models.PositiveSmallIntegerField("mois", choices=MOIS)
    annee = models.PositiveSmallIntegerField(
        "année",
        null=True,
        blank=True,
        validators=[MinValueValidator(2000), MaxValueValidator(2100)],
        help_text="Vide : le jour revient chaque année. Renseignée : cette année seulement.",
    )
    date_ouverture = models.DateField("date d'ouverture")
    date_fermeture = models.DateField(
        "date de fermeture",
        null=True,
        blank=True,
        help_text="Premier jour où le jour férié n'existe plus.",
    )

    objects = JourFerieQuerySet.as_manager()

    class Meta:
        verbose_name = "jour férié"
        verbose_name_plural = "jours fériés"
        ordering = ["mois", "jour", "annee", "date_ouverture"]
        default_permissions = NO_DELETE
        constraints = [
            closing_after_opening("jourferie_fermeture_apres_ouverture"),
            models.CheckConstraint(
                condition=Q(jour__gte=1, jour__lte=31) & Q(mois__gte=1, mois__lte=12),
                name="jourferie_jour_mois_valides",
                violation_error_message=FERIE_DATE_INVALIDE,
            ),
        ]

    def __str__(self):
        libelle = dict(MOIS).get(self.mois, "?")
        quand = f"{self.jour} {libelle}" + (f" {self.annee}" if self.annee else "")
        return f"{self.nom} ({quand})"

    def ouvert_le(self, jour: date) -> bool:
        return self.date_ouverture <= jour and (
            self.date_fermeture is None or jour < self.date_fermeture
        )

    def check_rules(self) -> None:
        check_closing_after_opening(self)
        errors: dict[str, list[str]] = {}
        if self.jour and self.mois:
            try:
                date(self.annee or 2000, self.mois, self.jour)  # 2000 has a 29 February
            except ValueError:
                errors["jour"] = [FERIE_DATE_INVALIDE]
        if not errors and self.jour and self.mois and self.date_ouverture:
            autres = JourFerie.objects.filter(jour=self.jour, mois=self.mois).exclude(pk=self.pk)
            if self.annee:
                autres = autres.filter(Q(annee__isnull=True) | Q(annee=self.annee))
            fin = self.date_fermeture
            autres = autres.filter(Q(date_fermeture__isnull=True)
                                   | Q(date_fermeture__gt=self.date_ouverture))  # fmt: skip
            if fin is not None:
                autres = autres.filter(date_ouverture__lt=fin)
            if autres.exists():
                errors["jour"] = [FERIE_EN_DOUBLE]
        raise_if(errors)

    def clean(self):
        super().clean()
        self.nom = (self.nom or "").strip()
        self.check_rules()

    def save(self, **kwargs):
        self.nom = (self.nom or "").strip()
        self.check_rules()
        super().save(**kwargs)


class TrancheHeures(models.TextChoices):
    """The overtime bands, in display order (overtime D1). The frontend mirrors this list."""

    JOUR = "jour", "Jour ouvrable"
    NUIT = "nuit", "Nuit"
    REPOS = "repos", "Repos hebdomadaire"
    FERIE = "ferie", "Jour férié"


MAJORATION_EN_DOUBLE = "Un taux est déjà ouvert pour cette tranche sur cette période."
MAJORATION_MAX = 300


class MajorationHeures(BaseModel):
    """The dated percentage added to an hour of one overtime band (overtime D3).

    One rate per band at a time. Pay applies the one open on the first of the month (variable
    items D10); a band without a rate still collects its hours.
    """

    module = "referentiels"

    Tranche = TrancheHeures

    tranche = models.CharField("tranche", max_length=10, choices=TrancheHeures.choices)
    taux = models.PositiveSmallIntegerField(
        "majoration (%)",
        validators=[MaxValueValidator(MAJORATION_MAX)],
        help_text=f"De 0 à {MAJORATION_MAX} %, en plus du taux horaire.",
    )
    date_ouverture = models.DateField("date d'ouverture")
    date_fermeture = models.DateField(
        "date de fermeture",
        null=True,
        blank=True,
        help_text="Premier jour où le taux ne s'applique plus.",
    )

    objects = ClassificationQuerySet.as_manager()

    class Meta:
        verbose_name = "majoration des heures supplémentaires"
        verbose_name_plural = "majorations des heures supplémentaires"
        # The bands in the order of D1, then the opening date.
        ordering = [
            Case(
                *(When(tranche=v, then=Value(i)) for i, v in enumerate(TrancheHeures.values)),
                output_field=models.IntegerField(),
            ),
            "date_ouverture",
        ]
        default_permissions = NO_DELETE
        constraints = [
            closing_after_opening("majorationheures_fermeture_apres_ouverture"),
            unique_per_period(
                "majorationheures_unique_par_periode", "tranche", message=MAJORATION_EN_DOUBLE
            ),
            models.CheckConstraint(
                condition=Q(tranche__in=TrancheHeures.values),
                name="majorationheures_tranche_valide",
                violation_error_message="Tranche inconnue.",
            ),
            models.CheckConstraint(
                condition=Q(taux__gte=0, taux__lte=MAJORATION_MAX),
                name="majorationheures_taux_valide",
                violation_error_message=f"La majoration va de 0 à {MAJORATION_MAX} %.",
            ),
        ]

    def __str__(self):
        return f"{self.get_tranche_display()} : {self.taux} %"

    def clean(self):
        super().clean()
        check_closing_after_opening(self)

    def save(self, **kwargs):
        check_closing_after_opening(self)
        super().save(**kwargs)


class Cle(models.TextChoices):
    """The general parameters later phases read, in display order (general parameters D2).
    The frontend mirrors this list."""

    AGE_LIMITE_ENFANT = "age_limite_enfant", "Âge limite des enfants à charge"
    ENFANTS_MAX = "enfants_max", "Nombre maximal d'enfants pris en charge"
    AGE_RETRAITE = "age_retraite", "Âge de la retraite"
    DUREE_CARRIERE = "duree_carriere", "Durée de carrière avant la retraite"
    TAILLE_MAX_PIECE = "taille_max_piece", "Taille maximale d'une pièce justificative"
    JOURS_CONGE_MOIS = "jours_conge_mois", "Jours de congé acquis par mois de service"
    ANCIENNETE_CONGE = "anciennete_conge", "Années d'ancienneté pour un jour de congé en plus"
    MALADIES_REPETEES = "maladies_repetees", "Congés de maladie en 12 mois avant une alerte"
    JOURS_BASE_PAIE = "jours_base_paie", "Jours de paie d'un mois complet"
    HEURES_JOUR_PAIE = "heures_jour_paie", "Heures de travail d'un jour de paie"
    NUIT_DEBUT = "nuit_debut", "Début de la nuit, pour les heures supplémentaires"
    NUIT_FIN = "nuit_fin", "Fin de la nuit, pour les heures supplémentaires"
    PLAFOND_HEURES_SUP = "plafond_heures_sup", "Plafond mensuel d'heures supplémentaires"
    VALIDITE_BON = "validite_bon", "Validité d'un bon de soins"
    SEUIL_FACTURE = "seuil_facture", "Facture de soins : seuil d'approbation"
    QUOTE_PART_SOINS = "quote_part_soins", "Soins : quote-part de l'agent"


class Definition(NamedTuple):
    unite: str
    minimum: int
    maximum: int


# Each key's unit and bounds: the bounds catch a typing error (D2, D9).
DEFINITIONS: dict[str, Definition] = {
    Cle.AGE_LIMITE_ENFANT: Definition("ans", 18, 30),
    Cle.ENFANTS_MAX: Definition("enfants", 1, 20),
    Cle.AGE_RETRAITE: Definition("ans", 55, 75),
    Cle.DUREE_CARRIERE: Definition("ans", 20, 45),
    Cle.TAILLE_MAX_PIECE: Definition("Mo", 1, 50),  # document storage D12
    Cle.JOURS_CONGE_MOIS: Definition("jours", 1, 3),  # annual leave D5
    Cle.ANCIENNETE_CONGE: Definition("ans", 1, 10),  # annual leave D6
    Cle.MALADIES_REPETEES: Definition("congés", 2, 12),  # maternity and sickness D16
    Cle.JOURS_BASE_PAIE: Definition("jours", 20, 31),  # days of absence for pay D6
    Cle.HEURES_JOUR_PAIE: Definition("h", 4, 12),  # variable items D8
    # Overtime D4: these bounds keep the night across midnight.
    Cle.NUIT_DEBUT: Definition("h", 17, 23),
    Cle.NUIT_FIN: Definition("h", 3, 8),
    Cle.PLAFOND_HEURES_SUP: Definition("h", 1, 200),  # overtime D5; no value, no ceiling
    Cle.VALIDITE_BON: Definition("jours", 1, 90),  # care vouchers D12
    # Dispute statement D5; no value, the Direction RH approves every invoice.
    Cle.SEUIL_FACTURE: Definition("USD", 50, 30000),
    Cle.QUOTE_PART_SOINS: Definition("%", 1, 100),  # agent share D7; no value, no share
}


class ParametreManquant(LookupError):
    """No value of a parameter is open on the day asked (general parameters D5)."""


class Parametre(BaseModel):
    """A dated integer value of one general parameter, such as the retirement age
    (general parameters D1 to D3).

    One value per key at a time; a new value closes the current row and opens
    another from its effective date (D7). Later phases read it with valeur_au().
    """

    module = "referentiels"

    Cle = Cle

    cle = models.CharField("paramètre", max_length=30, choices=Cle.choices)
    valeur = models.PositiveSmallIntegerField(
        "valeur",
        help_text=" ; ".join(
            f"{Cle(cle).label} : de {d.minimum} à {d.maximum} {d.unite}"
            for cle, d in DEFINITIONS.items()
        )
        + ".",
    )
    date_ouverture = models.DateField("date d'ouverture")
    date_fermeture = models.DateField(
        "date de fermeture",
        null=True,
        blank=True,
        help_text="Premier jour où la valeur ne s'applique plus.",
    )

    objects = ClassificationQuerySet.as_manager()

    class Meta:
        verbose_name = "paramètre"
        verbose_name_plural = "paramètres"
        # The key in the order of D2, then the opening date (D4).
        ordering = [
            Case(
                *(
                    When(cle=value, then=Value(position))
                    for position, value in enumerate(Cle.values)
                ),
                output_field=IntegerField(),
            ),
            "date_ouverture",
        ]
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=Q(cle__in=Cle.values),
                name="parametre_cle_valide",
                violation_error_message="Paramètre inconnu.",
            ),
            models.CheckConstraint(
                condition=functools.reduce(
                    operator.or_,
                    (
                        Q(cle=cle, valeur__gte=d.minimum, valeur__lte=d.maximum)
                        for cle, d in DEFINITIONS.items()
                    ),
                ),
                name="parametre_valeur_dans_les_bornes",
                violation_error_message="Valeur hors des bornes du paramètre.",
            ),
            closing_after_opening("parametre_fermeture_apres_ouverture"),
            unique_per_period(
                "parametre_une_valeur_par_periode",
                "cle",
                message="Ce paramètre a déjà une valeur sur une partie de cette période.",
            ),
        ]

    def __str__(self):
        libelle = self.get_cle_display() if self.cle else "?"
        return f"{libelle} : {self.valeur} {self.unite}".rstrip()

    @property
    def unite(self) -> str:
        definition = DEFINITIONS.get(self.cle)
        return definition.unite if definition else ""

    @classmethod
    def valeur_au(cls, cle: str, jour: date) -> int:
        """The value of a parameter open on a day (D5); raises ParametreManquant."""
        row = cls.objects.ouvertes(jour).filter(cle=cle).first()
        if row is None:
            raise ParametreManquant(
                f"Aucune valeur du paramètre « {Cle(cle).label} » au {fr(jour)}."
            )
        return row.valeur

    def check_rules(self) -> None:
        check_closing_after_opening(self)
        errors: dict[str, list[str]] = {}
        definition = DEFINITIONS.get(self.cle)
        if (
            definition
            and self.valeur is not None
            and not (definition.minimum <= self.valeur <= definition.maximum)
        ):
            errors["valeur"] = [
                f"Entre {definition.minimum} et {definition.maximum} {definition.unite}."
            ]
        if self.pk is not None:
            old = type(self)._base_manager.filter(pk=self.pk).values_list("cle", flat=True).first()
            if old is not None and old != self.cle:
                errors["cle"] = [
                    "Ne peut pas être modifié : fermez la valeur et ouvrez-en une pour l'autre "
                    "paramètre."
                ]
        raise_if(errors)

    def clean(self):
        super().clean()
        self.check_rules()

    def save(self, **kwargs):
        self.check_rules()
        super().save(**kwargs)


DELAI_MAX = 730
DELAIS_MAX = 10
DELAIS_REQUIS = "Indiquez au moins un délai d'alerte."
DELAI_HORS_BORNES = "Chaque délai est un nombre de jours de 1 à {max}."
DELAIS_EN_DOUBLE = "Un délai figure deux fois : {jours} jours."
DELAIS_TROP = f"Au plus {DELAIS_MAX} délais par type d'alerte."


class TypeAlerte(BaseModel):
    """A kind of deadline the alert engine watches, such as a child reaching the age limit
    (alert engine D5 to D7).

    Each type matches a calculator registered in code (apps.alertes.registre): its rows are
    created by the migration of the phase that brings the calculator, never through the API,
    and its code never changes. HR sets the lead times and the groups who receive its
    alerts; a change applies from the next run. Not dated: the run journal says which values
    a run used.
    """

    module = "referentiels"

    code = models.CharField("code", max_length=40, unique=True)
    nom = models.CharField("nom", max_length=150)
    delais_jours = ArrayField(
        models.PositiveSmallIntegerField(),
        verbose_name="délais d'alerte (jours)",
        help_text="Nombre de jours avant l'échéance où l'alerte s'ouvre, par exemple 90 et 30.",
    )
    actif = models.BooleanField(
        "actif", default=True, help_text="Un type inactif n'ouvre plus d'alerte."
    )
    groupes = models.ManyToManyField(
        "auth.Group",
        verbose_name="profils destinataires",
        blank=True,
        related_name="+",
        help_text="Profils qui lisent les alertes de ce type.",
    )

    class Meta:
        verbose_name = "type d'alerte"
        verbose_name_plural = "types d'alerte"
        ordering = ["nom"]
        default_permissions = ("view", "change")
        constraints = [
            models.CheckConstraint(
                condition=Q(delais_jours__len__gte=1),
                name="typealerte_au_moins_un_delai",
                violation_error_message=DELAIS_REQUIS,
            ),
            models.CheckConstraint(
                condition=Q(delais_jours__len__lte=DELAIS_MAX),
                name="typealerte_delais_max",
                violation_error_message=DELAIS_TROP,
            ),
        ]

    def __str__(self):
        return self.nom

    def normalise(self) -> None:
        """Lead times are kept from the largest to the smallest."""
        if self.delais_jours:
            self.delais_jours = sorted(self.delais_jours, reverse=True)

    def check_delais(self) -> None:
        delais = list(self.delais_jours or [])
        if not delais:
            raise_if({"delais_jours": [DELAIS_REQUIS]})
        if any(not 1 <= jours <= DELAI_MAX for jours in delais):
            raise_if({"delais_jours": [DELAI_HORS_BORNES.format(max=DELAI_MAX)]})
        doubles = sorted({jours for jours in delais if delais.count(jours) > 1})
        if doubles:
            raise_if({"delais_jours": [DELAIS_EN_DOUBLE.format(jours=doubles[0])]})

    def clean(self):
        super().clean()
        self.check_delais()
        self.normalise()

    def save(self, **kwargs):
        self.check_delais()
        self.normalise()
        super().save(**kwargs)

    @property
    def horizon(self) -> int:
        """The largest lead time: how far ahead the engine looks."""
        return max(self.delais_jours)

    def set_groupes(self, groupes, auteur=None) -> None:
        """Replace the recipient groups, with an audit entry of what was added and removed."""
        from apps.audit import service

        before = service.m2m_snapshot(self, ["groupes"])
        self.groupes.set(groupes)
        after = service.m2m_snapshot(self, ["groupes"])
        service.record(
            self,
            service.Action.MODIFICATION,
            service.m2m_changes(type(self), before, after),
            module=self.module,
            auteur=auteur,
        )
