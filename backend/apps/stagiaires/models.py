"""The interns' register, separate from the agents' (interns, ADM-19, ADM-23). See
specs/2026-12-08-interns.

An intern (Stagiaire) does one or several internships (Stage), one at a time. An internship and
each change of its last day (ChangementStage) is an operation of the validation workflow.
Nothing is deleted.
"""

import re
from datetime import date

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Case, F, OuterRef, Q, Subquery, Value, When
from django.db.models.functions import Coalesce, Greatest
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
    StatutAgent,
    chemin_document,
)
from apps.agents.models import ferme_le as ferme
from apps.core.models import NO_DELETE, BaseModel, BaseQuerySet
from apps.core.storage import get_document_storage
from apps.referentiels.models import fr
from apps.validations.models import EN_COURS, StatutOperation

NEVER_DELETED = "Un stagiaire, un stage ou sa modification ne sont jamais supprimés."
NAISSANCE_FUTURE = "La date de naissance ne peut pas être dans le futur."
FIN_AVANT_DEBUT = "Le dernier jour ne peut pas précéder le premier."
TYPE_FERME = "Ce type de stage n'est pas ouvert le {jour}."
UNITE_FERMEE = "Cette unité n'est pas ouverte le {jour}."
ENCADREUR_HORS_SERVICE = "Cet agent n'est pas en service le {jour}."
PRIME_POSITIVE = "La prime doit être positive ; laissez vide s'il n'y en a pas."
CHEVAUCHE = "Ce stagiaire a déjà un stage du {debut} au {fin}."
STAGE_FIGE = "Ce stage est en cours de validation ou validé : il ne se corrige plus."
CHANGEMENT_FIGE = "Cette modification est en cours de validation ou validée."
DEJA_ENGAGE = "Ce stagiaire a été engagé comme agent : ses stages ne changent plus."
ANNULATION_INCOMPLETE = "Une annulation porte sa date et son motif."
ATTESTATION_INCOMPLETE = "Une attestation porte son numéro et sa date."
ATTESTATION = {"numero_attestation", "date_attestation", "attestation_par"}
ANNULATION = {"date_annulation", "motif_annulation", "annule_par"}


class StatutStage(models.TextChoices):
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


class Stagiaire(NonSupprimable, BaseModel):
    """A person who does one or several internships (D1). No matricule: they are in no agent
    list, count or pay. Once hired, `agent` links both files (D17)."""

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
    agent = models.OneToOneField(
        Agent,
        verbose_name="engagé comme agent",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        editable=False,
        related_name="stagiaire",
    )

    class Meta:
        verbose_name = "stagiaire"
        verbose_name_plural = "stagiaires"
        ordering = ["nom", "postnom", "prenom", "pk"]
        default_permissions = NO_DELETE
        permissions = [
            ("view_contact_stagiaire", "Lire le téléphone et le courriel des stagiaires"),
            ("corriger_identite", "Corriger l'identité d'un stagiaire validé"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(nom__regex=r"\S"),
                name="stagiaire_nom_renseigne",
                violation_error_message="Le nom est obligatoire.",
            ),
            models.CheckConstraint(
                condition=Q(sexe__in=["M", "F"]),
                name="stagiaire_sexe_valide",
                violation_error_message="Sexe inconnu.",
            ),
            models.CheckConstraint(
                condition=Q(date_naissance__gte=EARLIEST_BIRTH),
                name="stagiaire_naissance_apres_1900",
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


class StageQuerySet(BaseQuerySet):
    def complets(self, jour: date | None = None) -> "StageQuerySet":
        """Annotate `fin`, the actual last day: that of the last validated change, else the
        first one entered (D6); `fin_possible`, the later of it and of a change awaiting
        validation; and `statut` on a day (D8)."""
        jour = jour or timezone.localdate()
        changements = ChangementStage.objects.filter(stage=OuterRef("pk")).order_by("-pk")
        valides = changements.filter(operation__statut=StatutOperation.VALIDEE)
        attendus = changements.filter(operation__statut__in=EN_COURS)
        return self.annotate(
            fin=Coalesce(Subquery(valides.values("date_fin")[:1]), F("date_fin")),
        ).annotate(
            # Greatest ignores NULL on PostgreSQL.
            fin_possible=Greatest(F("fin"), Subquery(attendus.values("date_fin")[:1])),
            statut=Case(
                When(date_annulation__isnull=False, then=Value(StatutStage.ANNULE)),
                When(operation__statut=StatutOperation.BROUILLON,
                     then=Value(StatutStage.BROUILLON)),
                When(operation__statut__in=EN_COURS, then=Value(StatutStage.SOUMIS)),
                When(operation__statut=StatutOperation.REJETEE, then=Value(StatutStage.REJETE)),
                When(date_debut__gt=jour, then=Value(StatutStage.A_VENIR)),
                When(fin__lt=jour, then=Value(StatutStage.TERMINE)),
                default=Value(StatutStage.EN_COURS),
                output_field=models.CharField(),
            ),
        )  # fmt: skip

    def valides(self) -> "StageQuerySet":
        """The internships that count: validated, not cancelled."""
        return self.filter(operation__statut=StatutOperation.VALIDEE, date_annulation__isnull=True)

    def comptes(self) -> "StageQuerySet":
        """Those that take the intern's time: neither rejected nor cancelled."""
        return self.filter(date_annulation__isnull=True).exclude(
            operation__statut=StatutOperation.REJETEE
        )


class Stage(NonSupprimable, BaseModel):
    """One internship (D2): the dates as first entered; its actual last day is `fin`, annotated
    by complets(). Frozen once submitted, but for its cancellation
    (D7) and its certificate (D14)."""

    module = "agents"

    stagiaire = models.ForeignKey(
        Stagiaire, verbose_name="stagiaire", on_delete=models.PROTECT, related_name="stages"
    )
    type = models.ForeignKey(
        "referentiels.TypeStage",
        verbose_name="type de stage",
        on_delete=models.PROTECT,
        related_name="stages",
    )
    etablissement = models.CharField("établissement", max_length=150)
    filiere = models.CharField("filière", max_length=150, blank=True)
    unite = models.ForeignKey(
        "referentiels.UniteOrganisationnelle",
        verbose_name="unité d'accueil",
        on_delete=models.PROTECT,
        related_name="stages",
    )
    encadreur = models.ForeignKey(
        Agent, verbose_name="encadreur", on_delete=models.PROTECT, related_name="stages_encadres"
    )
    date_debut = models.DateField("premier jour")
    date_fin = models.DateField("dernier jour")
    prime = models.DecimalField(
        "prime mensuelle (USD)", max_digits=8, decimal_places=2, null=True, blank=True
    )
    operation = models.OneToOneField(
        "validations.Operation",
        verbose_name="opération",
        on_delete=models.PROTECT,
        editable=False,
        related_name="stage",
    )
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

    # The certificate (D14): « ATS/2026/0001 », one series per year, given once.
    numero_attestation = models.CharField(
        "numéro de l'attestation", max_length=20, blank=True, editable=False
    )
    date_attestation = models.DateField("date de l'attestation", null=True, editable=False)
    attestation_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="attestation établie par",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        editable=False,
        related_name="+",
    )

    objects = StageQuerySet.as_manager()

    class Meta:
        verbose_name = "stage"
        verbose_name_plural = "stages"
        ordering = ["-date_debut", "-pk"]
        default_permissions = NO_DELETE
        permissions = [("view_primes", "Lire les primes des stagiaires")]
        constraints = [
            models.CheckConstraint(
                condition=Q(date_fin__gte=F("date_debut")),
                name="stage_fin_apres_debut",
                violation_error_message=FIN_AVANT_DEBUT,
            ),
            models.CheckConstraint(
                condition=Q(prime__isnull=True) | Q(prime__gt=0),
                name="stage_prime_positive",
                violation_error_message=PRIME_POSITIVE,
            ),
            models.CheckConstraint(
                condition=Q(
                    date_annulation__isnull=True, motif_annulation="", annule_par__isnull=True
                )
                | (Q(date_annulation__isnull=False) & ~Q(motif_annulation="")),
                name="stage_annulation_complete",
                violation_error_message=ANNULATION_INCOMPLETE,
            ),
            models.CheckConstraint(
                condition=Q(
                    numero_attestation="",
                    date_attestation__isnull=True,
                    attestation_par__isnull=True,
                )
                | (
                    ~Q(numero_attestation="")
                    & Q(date_attestation__isnull=False, date_annulation__isnull=True)
                ),
                name="stage_attestation_complete",
                violation_error_message=ATTESTATION_INCOMPLETE,
            ),
            models.UniqueConstraint(
                fields=["numero_attestation"],
                condition=~Q(numero_attestation=""),
                name="stage_attestation_unique",
            ),
        ]

    def __str__(self):
        stagiaire = self.stagiaire if self.stagiaire_id else "?"
        if not (self.date_debut and self.date_fin):
            return f"Stage de {stagiaire}"
        return f"Stage de {stagiaire}, du {fr(self.date_debut)} au {fr(self.date_fin)}"

    def normalise(self) -> None:
        for name in ("etablissement", "filiere"):
            setattr(self, name, " ".join((getattr(self, name) or "").split()))

    def check_saisie(self, errors: dict[str, list[str]]) -> None:
        """D2: what the first day decides, and the dates."""
        debut = self.date_debut
        if not debut:
            return
        if self.date_fin and self.date_fin < debut:
            errors["date_fin"] = [FIN_AVANT_DEBUT]
        if self.prime is not None and self.prime <= 0:
            errors["prime"] = [PRIME_POSITIVE]
        if self.type_id and ferme(self.type, debut):
            errors["type"] = [TYPE_FERME.format(jour=fr(debut))]
        if self.unite_id and ferme(self.unite, debut):
            errors["unite"] = [UNITE_FERMEE.format(jour=fr(debut))]
        if self.encadreur_id and self.encadreur.statut_au(debut) != StatutAgent.ACTIF:
            errors["encadreur"] = [ENCADREUR_HORS_SERVICE.format(jour=fr(debut))]

    def check_chevauchement(self, fin: date, errors: dict[str, list[str]]) -> None:
        """D1: one internship at a time, up to `fin`, changes awaiting validation included."""
        if not (self.stagiaire_id and self.date_debut):
            return
        autre = (
            Stage.objects.filter(stagiaire_id=self.stagiaire_id, date_debut__lte=fin)
            .exclude(pk=self.pk)
            .comptes()
            .complets()
            .filter(fin_possible__gte=self.date_debut)
            .first()
        )
        if autre is not None:
            errors.setdefault("date_fin", []).append(
                CHEVAUCHE.format(debut=fr(autre.date_debut), fin=fr(autre.fin_possible))
            )

    def check_rules(self, update_fields=None) -> None:
        if update_fields and (
            set(update_fields) <= ANNULATION or set(update_fields) <= ATTESTATION
        ):
            return  # services.annuler() and attester() check
        errors: dict[str, list[str]] = {}
        if self.pk is not None:
            statut = StatutOperation(
                Stage.objects.values_list("operation__statut", flat=True).get(pk=self.pk)
            )
            if statut in (*EN_COURS, StatutOperation.VALIDEE):
                raise ValidationError(STAGE_FIGE)
        if self.stagiaire_id and self.stagiaire.agent_id:
            raise ValidationError(DEJA_ENGAGE)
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


class ChangementStage(NonSupprimable, BaseModel):
    """A new last day, later or earlier, with its reason (D6). It counts once validated; the
    checks are in services.py, which locks the intern."""

    module = "agents"

    stage = models.ForeignKey(
        Stage, verbose_name="stage", on_delete=models.PROTECT, related_name="changements"
    )
    date_fin = models.DateField("nouveau dernier jour")
    motif = models.TextField("motif")
    operation = models.OneToOneField(
        "validations.Operation",
        verbose_name="opération",
        on_delete=models.PROTECT,
        editable=False,
        related_name="changement_stage",
    )

    class Meta:
        verbose_name = "prolongation ou fin de stage"
        verbose_name_plural = "prolongations et fins de stage"
        ordering = ["pk"]
        default_permissions = ("view",)

    def __str__(self):
        jour = fr(self.date_fin) if self.date_fin else "?"
        return f"{self.stage} : dernier jour au {jour}"

    def save(self, **kwargs):
        if self.pk is not None:
            old = ChangementStage.objects.select_related("operation").get(pk=self.pk)
            if old.operation.statut in (*EN_COURS, StatutOperation.VALIDEE):
                raise ValidationError(CHANGEMENT_FIGE)
        super().save(**kwargs)


class DocumentStagiaire(NonSupprimable, BaseModel):
    """A scanned document of an intern (D11): optional, with a title, encrypted on disk as the
    agents' are. A wrong one is withdrawn with a reason; nothing else changes."""

    module = "agents"
    FIXES = ("stagiaire_id", "titre", "fichier", "nom_original", "type_mime", "taille")

    stagiaire = models.ForeignKey(
        Stagiaire, verbose_name="stagiaire", on_delete=models.PROTECT, related_name="documents"
    )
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
        verbose_name = "document de stagiaire"
        verbose_name_plural = "documents de stagiaire"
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
                name="documentstagiaire_retrait_coherent",
                violation_error_message=RETRAIT_INCOHERENT,
            ),
        ]

    def __str__(self):
        # The audit log shows it to readers who may not know the title (D19).
        return f"Document de {self.stagiaire}"

    def save(self, **kwargs):
        if self.pk is not None:
            old = DocumentStagiaire.objects.get(pk=self.pk)
            if any(getattr(old, name) != getattr(self, name) for name in self.FIXES):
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
