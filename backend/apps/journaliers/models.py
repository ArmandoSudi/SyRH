"""The day labourers' register, separate from the agents' (day labourers, ADM-21 to ADM-23). See
specs/2026-12-08-day-labourers.

A day labourer (Journalier) has one or several engagements (Engagement), one at a time, each with
its daily rate. What this register shares with the interns' is in apps.registres.
"""

from django.db import models
from django.db.models import Q

from apps.agents.models import Agent
from apps.registres.models import Changement, DocumentPersonne, Periode, Personne

TAUX_POSITIF = "Le taux journalier doit être positif."
CHEVAUCHE = "Ce journalier a déjà un engagement du {debut} au {fin}."
ENGAGEMENT_FIGE = "Cet engagement est en cours de validation ou validé : il ne se corrige plus."
DEJA_ENGAGE = "Ce journalier a été engagé comme agent : ses engagements ne changent plus."


class Journalier(Personne):
    """A person paid by the day (D1). Once hired, `agent` links both files (D15)."""

    agent = models.OneToOneField(
        Agent,
        verbose_name="engagé comme agent",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        editable=False,
        related_name="journalier",
    )

    class Meta(Personne.Meta):
        verbose_name = "journalier"
        verbose_name_plural = "journaliers"
        permissions = [
            ("view_contact_journalier", "Lire le téléphone et le courriel des journaliers"),
            ("corriger_identite", "Corriger l'identité d'un journalier validé"),
        ]


class Engagement(Periode):
    """A task in a service at a daily rate (D2). A new rate is a new engagement, so the days
    already worked keep theirs."""

    PERSONNE = "journalier"
    FIGE = ENGAGEMENT_FIGE
    CHEVAUCHE = CHEVAUCHE
    DEJA_ENGAGE = DEJA_ENGAGE

    journalier = models.ForeignKey(
        Journalier, verbose_name="journalier", on_delete=models.PROTECT, related_name="engagements"
    )
    unite = models.ForeignKey(
        "referentiels.UniteOrganisationnelle",
        verbose_name="service",
        on_delete=models.PROTECT,
        related_name="engagements_journaliers",
    )
    tache = models.CharField("tâche", max_length=150)
    taux = models.DecimalField("taux journalier (USD)", max_digits=7, decimal_places=2)
    operation = models.OneToOneField(
        "validations.Operation",
        verbose_name="opération",
        on_delete=models.PROTECT,
        editable=False,
        related_name="engagement_journalier",
    )

    class Meta(Periode.Meta):
        verbose_name = "engagement"
        verbose_name_plural = "engagements"
        permissions = [
            ("view_montants", "Lire les taux, jours prestés et montants des journaliers")
        ]
        constraints = [
            *Periode.Meta.constraints,
            models.CheckConstraint(
                condition=Q(taux__gt=0),
                name="engagement_taux_positif",
                violation_error_message=TAUX_POSITIF,
            ),
        ]

    def normalise(self) -> None:
        self.tache = " ".join((self.tache or "").split())

    def check_saisie(self, errors: dict[str, list[str]]) -> None:
        super().check_saisie(errors)
        if self.taux is not None and self.taux <= 0:
            errors["taux"] = [TAUX_POSITIF]


class ChangementEngagement(Changement):
    """A new last day (D5)."""

    PERIODE = "engagement"

    engagement = models.ForeignKey(
        Engagement, verbose_name="engagement", on_delete=models.PROTECT, related_name="changements"
    )
    operation = models.OneToOneField(
        "validations.Operation",
        verbose_name="opération",
        on_delete=models.PROTECT,
        editable=False,
        related_name="changement_engagement",
    )

    class Meta(Changement.Meta):
        verbose_name = "prolongation ou fin d'engagement"
        verbose_name_plural = "prolongations et fins d'engagement"


class DocumentJournalier(DocumentPersonne):
    """A scanned document of a day labourer (D8)."""

    PERSONNE = "journalier"

    journalier = models.ForeignKey(
        Journalier, verbose_name="journalier", on_delete=models.PROTECT, related_name="documents"
    )

    class Meta(DocumentPersonne.Meta):
        verbose_name = "document de journalier"
        verbose_name_plural = "documents de journalier"
