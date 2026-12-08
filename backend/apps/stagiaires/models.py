"""The interns' register, separate from the agents' (interns, ADM-19, ADM-23). See
specs/2026-12-08-interns.

An intern (Stagiaire) does one or several internships (Stage), one at a time. What this register
shares with the day labourers' is in apps.registres.
"""

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.agents.models import Agent, StatutAgent
from apps.agents.models import ferme_le as ferme
from apps.referentiels.models import fr

# NEVER_DELETED, CHANGEMENT_FIGE and FIN_AVANT_DEBUT are read from here by the tests,
# NonSupprimable by the first migrations.
from apps.registres.models import (  # noqa: F401
    ANNULATION,
    CHANGEMENT_FIGE,
    FIN_AVANT_DEBUT,
    NEVER_DELETED,
    Changement,
    DocumentPersonne,
    NonSupprimable,
    Periode,
    Personne,
)

TYPE_FERME = "Ce type de stage n'est pas ouvert le {jour}."
ENCADREUR_HORS_SERVICE = "Cet agent n'est pas en service le {jour}."
PRIME_POSITIVE = "La prime doit être positive ; laissez vide s'il n'y en a pas."
CHEVAUCHE = "Ce stagiaire a déjà un stage du {debut} au {fin}."
STAGE_FIGE = "Ce stage est en cours de validation ou validé : il ne se corrige plus."
DEJA_ENGAGE = "Ce stagiaire a été engagé comme agent : ses stages ne changent plus."
ATTESTATION_INCOMPLETE = "Une attestation porte son numéro et sa date."
ATTESTATION = {"numero_attestation", "date_attestation", "attestation_par"}


class Stagiaire(Personne):
    """A person who does one or several internships (D1). Once hired, `agent` links both files
    (D17)."""

    agent = models.OneToOneField(
        Agent,
        verbose_name="engagé comme agent",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        editable=False,
        related_name="stagiaire",
    )

    class Meta(Personne.Meta):
        verbose_name = "stagiaire"
        verbose_name_plural = "stagiaires"
        permissions = [
            ("view_contact_stagiaire", "Lire le téléphone et le courriel des stagiaires"),
            ("corriger_identite", "Corriger l'identité d'un stagiaire validé"),
        ]


class Stage(Periode):
    """One internship (D2). Frozen once submitted, but for its cancellation (D7) and its
    certificate (D14)."""

    PERSONNE = "stagiaire"
    FIGE = STAGE_FIGE
    CHEVAUCHE = CHEVAUCHE
    DEJA_ENGAGE = DEJA_ENGAGE
    TOUJOURS = (ANNULATION, ATTESTATION)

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

    class Meta(Periode.Meta):
        verbose_name = "stage"
        verbose_name_plural = "stages"
        permissions = [("view_primes", "Lire les primes des stagiaires")]
        constraints = [
            *Periode.Meta.constraints,
            models.CheckConstraint(
                condition=Q(prime__isnull=True) | Q(prime__gt=0),
                name="stage_prime_positive",
                violation_error_message=PRIME_POSITIVE,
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

    def normalise(self) -> None:
        for name in ("etablissement", "filiere"):
            setattr(self, name, " ".join((getattr(self, name) or "").split()))

    def check_saisie(self, errors: dict[str, list[str]]) -> None:
        super().check_saisie(errors)
        debut = self.date_debut
        if not debut:
            return
        if self.prime is not None and self.prime <= 0:
            errors["prime"] = [PRIME_POSITIVE]
        if self.type_id and ferme(self.type, debut):
            errors["type"] = [TYPE_FERME.format(jour=fr(debut))]
        if self.encadreur_id and self.encadreur.statut_au(debut) != StatutAgent.ACTIF:
            errors["encadreur"] = [ENCADREUR_HORS_SERVICE.format(jour=fr(debut))]


class ChangementStage(Changement):
    """A new last day (D6)."""

    PERIODE = "stage"

    stage = models.ForeignKey(
        Stage, verbose_name="stage", on_delete=models.PROTECT, related_name="changements"
    )
    operation = models.OneToOneField(
        "validations.Operation",
        verbose_name="opération",
        on_delete=models.PROTECT,
        editable=False,
        related_name="changement_stage",
    )

    class Meta(Changement.Meta):
        verbose_name = "prolongation ou fin de stage"
        verbose_name_plural = "prolongations et fins de stage"


class DocumentStagiaire(DocumentPersonne):
    """A scanned document of an intern (D11)."""

    PERSONNE = "stagiaire"

    stagiaire = models.ForeignKey(
        Stagiaire, verbose_name="stagiaire", on_delete=models.PROTECT, related_name="documents"
    )

    class Meta(DocumentPersonne.Meta):
        verbose_name = "document de stagiaire"
        verbose_name_plural = "documents de stagiaire"
