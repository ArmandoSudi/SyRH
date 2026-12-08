"""What the registers of people outside the staff share: the interns (apps.stagiaires) and the
day labourers (apps.journaliers). Abstract models only, so this package is not an installed app.

A person (Personne) has one or several dated periods (Periode: an internship, an engagement), one
at a time. A period and each change of its last day (Changement) is an operation of the
validation workflow. Nothing is deleted. The decision numbers are those of
specs/2026-12-08-interns.
"""

import re
from datetime import date

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Case, F, OuterRef, Q, Subquery, Value, When
from django.db.models.functions import Coalesce, Greatest, Least
from django.utils import timezone

from apps.agents.models import (
    DEJA_RETIRE,
    DOCUMENT_FIXE,
    DOCUMENT_TYPES_MIME,
    EARLIEST_BIRTH,
    MOTIF_COURT,
    MOTIF_MIN,
    PHONE_HELP,
    PHONE_PATTERN,
    RETRAIT_INCOHERENT,
    Agent,
    chemin_document,
)
from apps.agents.models import ferme_le as ferme
from apps.core.models import NO_DELETE, BaseModel, BaseQuerySet
from apps.core.storage import get_document_storage
from apps.referentiels.models import fr
from apps.validations.models import EN_COURS, StatutOperation

NEVER_DELETED = "Rien ne se supprime dans ce registre."
NAISSANCE_FUTURE = "La date de naissance ne peut pas être dans le futur."
FIN_AVANT_DEBUT = "Le dernier jour ne peut pas précéder le premier."
UNITE_FERMEE = "Cette unité n'est pas ouverte le {jour}."
CHANGEMENT_FIGE = "Cette modification est en cours de validation ou validée."
ANNULATION_INCOMPLETE = "Une annulation porte sa date et son motif."
ANNULATION = {"date_annulation", "motif_annulation", "annule_par"}


class StatutPeriode(models.TextChoices):
    """Computed, never stored (D8)."""

    BROUILLON = "brouillon", "Brouillon"
    SOUMIS = "soumis", "Soumis"
    REJETE = "rejete", "Rejeté"
    A_VENIR = "a_venir", "À venir"
    EN_COURS = "en_cours", "En cours"
    TERMINE = "termine", "Terminé"
    ANNULE = "annule", "Annulé"


class NonSupprimable:
    def delete(self, *args, **kwargs):
        raise PermissionError(NEVER_DELETED)


class Personne(NonSupprimable, BaseModel):
    """Their identity (D1). No matricule: they are in no agent list, count or pay. A register
    adds `agent`, set once they are hired."""

    module = "agents"

    nom = models.CharField("nom", max_length=100)
    postnom = models.CharField("postnom", max_length=100, blank=True)
    prenom = models.CharField("prénom", max_length=100, blank=True)
    sexe = models.CharField("sexe", max_length=1, choices=Agent.Sexe.choices)
    date_naissance = models.DateField("date de naissance")
    lieu_naissance = models.CharField("lieu de naissance", max_length=150)
    nationalite = models.CharField("nationalité", max_length=100, default="Congolaise")
    telephone = models.CharField("téléphone", max_length=20, blank=True, help_text=PHONE_HELP)
    courriel = models.EmailField("courriel", blank=True)

    class Meta:
        abstract = True
        ordering = ["nom", "postnom", "prenom", "pk"]
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=Q(nom__regex=r"\S"),
                name="%(class)s_nom_renseigne",
                violation_error_message="Le nom est obligatoire.",
            ),
            models.CheckConstraint(
                condition=Q(sexe__in=["M", "F"]),
                name="%(class)s_sexe_valide",
                violation_error_message="Sexe inconnu.",
            ),
            models.CheckConstraint(
                condition=Q(date_naissance__gte=EARLIEST_BIRTH),
                name="%(class)s_naissance_apres_1900",
                violation_error_message="La date de naissance doit être après 1900.",
            ),
        ]

    def __str__(self):
        return " ".join(part for part in (self.nom, self.postnom, self.prenom) if part)

    def normalise(self) -> None:
        for name in ("nom", "postnom", "prenom", "lieu_naissance", "nationalite"):
            setattr(self, name, (getattr(self, name) or "").strip())
        self.telephone = " ".join((self.telephone or "").split())
        self.courriel = (self.courriel or "").strip().lower()

    def check_rules(self) -> None:
        errors: dict[str, list[str]] = {}
        if isinstance(self.date_naissance, date) and self.date_naissance > timezone.localdate():
            errors["date_naissance"] = [NAISSANCE_FUTURE]
        if self.telephone and not re.fullmatch(PHONE_PATTERN, self.telephone):
            errors["telephone"] = [PHONE_HELP]
        if errors:
            raise ValidationError(errors)

    def clean(self):
        super().clean()
        self.normalise()
        self.check_rules()

    def save(self, **kwargs):
        self.normalise()
        self.check_rules()
        super().save(**kwargs)


class PeriodeQuerySet(BaseQuerySet):
    def complets(self, jour: date | None = None) -> "PeriodeQuerySet":
        """Annotate `fin`, the actual last day: that of the last validated change, else the
        first one entered (D6); `fin_possible` and `fin_certaine`, the later and the earlier of
        it and of a change awaiting validation; and `statut` on a day (D8)."""
        jour = jour or timezone.localdate()
        lien = self.model._meta.get_field("changements")
        changements = lien.related_model.objects.filter(
            **{lien.field.name: OuterRef("pk")}
        ).order_by("-pk")
        valides = changements.filter(operation__statut=StatutOperation.VALIDEE)
        attendus = changements.filter(operation__statut__in=EN_COURS)
        statut = StatutPeriode
        return self.annotate(
            fin=Coalesce(Subquery(valides.values("date_fin")[:1]), F("date_fin")),
        ).annotate(
            # Greatest and Least ignore NULL on PostgreSQL.
            fin_possible=Greatest(F("fin"), Subquery(attendus.values("date_fin")[:1])),
            fin_certaine=Least(F("fin"), Subquery(attendus.values("date_fin")[:1])),
            statut=Case(
                When(date_annulation__isnull=False, then=Value(statut.ANNULE)),
                When(operation__statut=StatutOperation.BROUILLON, then=Value(statut.BROUILLON)),
                When(operation__statut__in=EN_COURS, then=Value(statut.SOUMIS)),
                When(operation__statut=StatutOperation.REJETEE, then=Value(statut.REJETE)),
                When(date_debut__gt=jour, then=Value(statut.A_VENIR)),
                When(fin__lt=jour, then=Value(statut.TERMINE)),
                default=Value(statut.EN_COURS),
                output_field=models.CharField(),
            ),
        )

    def valides(self) -> "PeriodeQuerySet":
        """Those that count: validated, not cancelled."""
        return self.filter(operation__statut=StatutOperation.VALIDEE, date_annulation__isnull=True)

    def comptes(self) -> "PeriodeQuerySet":
        """Those that take the person's time: neither rejected nor cancelled."""
        return self.filter(date_annulation__isnull=True).exclude(
            operation__statut=StatutOperation.REJETEE
        )


class Periode(NonSupprimable, BaseModel):
    """A dated period (D2): the dates as first entered; its actual last day is `fin`, annotated
    by complets(). Frozen once submitted, but for `TOUJOURS`. A register adds the person, under
    the name `PERSONNE`, the host unit (`unite`) and the operation."""

    module = "agents"
    PERSONNE: str
    FIGE: str
    CHEVAUCHE: str
    DEJA_ENGAGE: str
    # Sets of fields saved after the validation; services.py checks them.
    TOUJOURS: tuple[set[str], ...] = (ANNULATION,)

    date_debut = models.DateField("premier jour")
    date_fin = models.DateField("dernier jour")
    date_annulation = models.DateTimeField(
        "date de l'annulation", null=True, blank=True, editable=False
    )
    motif_annulation = models.TextField("motif de l'annulation", blank=True, editable=False)
    annule_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="annulé par",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        editable=False,
        related_name="+",
    )

    objects = PeriodeQuerySet.as_manager()

    class Meta:
        abstract = True
        ordering = ["-date_debut", "-pk"]
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=Q(date_fin__gte=F("date_debut")),
                name="%(class)s_fin_apres_debut",
                violation_error_message=FIN_AVANT_DEBUT,
            ),
            models.CheckConstraint(
                condition=Q(
                    date_annulation__isnull=True, motif_annulation="", annule_par__isnull=True
                )
                | (Q(date_annulation__isnull=False) & ~Q(motif_annulation="")),
                name="%(class)s_annulation_complete",
                violation_error_message=ANNULATION_INCOMPLETE,
            ),
        ]

    @property
    def personne_id(self) -> int | None:
        return getattr(self, f"{self.PERSONNE}_id")

    @property
    def personne(self) -> Personne:
        return getattr(self, self.PERSONNE)

    def __str__(self):
        nom = self._meta.verbose_name.capitalize()
        personne = self.personne if self.personne_id else "?"
        if not (self.date_debut and self.date_fin):
            return f"{nom} de {personne}"
        return f"{nom} de {personne}, du {fr(self.date_debut)} au {fr(self.date_fin)}"

    def normalise(self) -> None:
        """Tidy the typed text."""

    def check_saisie(self, errors: dict[str, list[str]]) -> None:
        """D2: what the first day decides, and the dates."""
        if not self.date_debut:
            return
        if self.date_fin and self.date_fin < self.date_debut:
            errors["date_fin"] = [FIN_AVANT_DEBUT]
        if self.unite_id and ferme(self.unite, self.date_debut):
            errors["unite"] = [UNITE_FERMEE.format(jour=fr(self.date_debut))]

    def check_chevauchement(self, fin: date, errors: dict[str, list[str]]) -> None:
        """D1: one period at a time, up to `fin`, changes awaiting validation included."""
        if not (self.personne_id and self.date_debut):
            return
        autre = (
            type(self)
            .objects.filter(**{f"{self.PERSONNE}_id": self.personne_id}, date_debut__lte=fin)
            .exclude(pk=self.pk)
            .comptes()
            .complets()
            .filter(fin_possible__gte=self.date_debut)
            .first()
        )
        if autre is not None:
            errors.setdefault("date_fin", []).append(
                self.CHEVAUCHE.format(debut=fr(autre.date_debut), fin=fr(autre.fin_possible))
            )

    def check_rules(self, update_fields=None) -> None:
        if update_fields and any(set(update_fields) <= champs for champs in self.TOUJOURS):
            return
        errors: dict[str, list[str]] = {}
        if self.pk is not None:
            statut = StatutOperation(
                type(self).objects.values_list("operation__statut", flat=True).get(pk=self.pk)
            )
            if statut in (*EN_COURS, StatutOperation.VALIDEE):
                raise ValidationError(self.FIGE)
        if self.personne_id and self.personne.agent_id:
            raise ValidationError(self.DEJA_ENGAGE)
        self.check_saisie(errors)
        if not errors and self.date_fin:
            self.check_chevauchement(self.date_fin, errors)
        if errors:
            raise ValidationError(errors)

    def clean(self):
        super().clean()
        self.normalise()
        self.check_rules()

    def save(self, **kwargs):
        self.normalise()
        self.check_rules(kwargs.get("update_fields"))
        super().save(**kwargs)


class Changement(NonSupprimable, BaseModel):
    """A new last day, later or earlier, with its reason (D6). It counts once validated; the
    checks are in services.py, which locks the person. A register adds the period, under the
    name `PERIODE` with the reverse name `changements`, and the operation."""

    module = "agents"
    PERIODE: str

    date_fin = models.DateField("nouveau dernier jour")
    motif = models.TextField("motif")

    class Meta:
        abstract = True
        ordering = ["pk"]
        default_permissions = ("view",)

    @property
    def periode_id(self) -> int:
        return getattr(self, f"{self.PERIODE}_id")

    def __str__(self):
        jour = fr(self.date_fin) if self.date_fin else "?"
        return f"{getattr(self, self.PERIODE)} : dernier jour au {jour}"

    def save(self, **kwargs):
        if self.pk is not None:
            old = type(self).objects.select_related("operation").get(pk=self.pk)
            if old.operation.statut in (*EN_COURS, StatutOperation.VALIDEE):
                raise ValidationError(CHANGEMENT_FIGE)
        super().save(**kwargs)


class DocumentPersonne(NonSupprimable, BaseModel):
    """A scanned document (D11): optional, with a title, encrypted on disk as the agents' are. A
    wrong one is withdrawn with a reason; nothing else changes. A register adds the person, under
    the name `PERSONNE`."""

    module = "agents"
    PERSONNE: str
    FIXES = ("titre", "fichier", "nom_original", "type_mime", "taille")

    titre = models.CharField("titre", max_length=150)
    fichier = models.FileField(
        "fichier", storage=get_document_storage, upload_to=chemin_document, max_length=100
    )
    nom_original = models.CharField("nom du fichier déposé", max_length=150)
    type_mime = models.CharField("format", max_length=30, choices=DOCUMENT_TYPES_MIME)
    taille = models.PositiveIntegerField("taille (octets)")
    retire = models.BooleanField("retiré", default=False)
    motif_retrait = models.TextField("motif du retrait", blank=True)
    date_retrait = models.DateTimeField("date du retrait", null=True, blank=True)
    retire_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="retiré par",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )

    class Meta:
        abstract = True
        ordering = ["-date_creation", "-pk"]
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=Q(
                    retire=False,
                    motif_retrait="",
                    date_retrait__isnull=True,
                    retire_par__isnull=True,
                )
                | Q(retire=True, motif_retrait__regex=r"\S", date_retrait__isnull=False),
                name="%(class)s_retrait_coherent",
                violation_error_message=RETRAIT_INCOHERENT,
            ),
        ]

    def __str__(self):
        # The audit log shows it to readers who may not know the title (D19).
        return f"Document de {getattr(self, self.PERSONNE)}"

    def save(self, **kwargs):
        if self.pk is not None:
            old = type(self).objects.get(pk=self.pk)
            fixes = (f"{self.PERSONNE}_id", *self.FIXES)
            if any(getattr(old, name) != getattr(self, name) for name in fixes):
                raise ValidationError(DOCUMENT_FIXE)
        super().save(**kwargs)

    def retirer(self, motif: str, auteur) -> None:
        if self.retire:
            raise ValidationError({"motif": [DEJA_RETIRE]})
        motif = (motif or "").strip()
        if len(motif) < MOTIF_MIN:
            raise ValidationError({"motif": [MOTIF_COURT]})
        self.retire = True
        self.motif_retrait = motif
        self.date_retrait = timezone.now()
        self.retire_par = auteur
        self.modifie_par = auteur
        self.save()
