"""The day labourers' register, separate from the agents' (day labourers, ADM-21 to ADM-23). See
specs/2026-12-08-day-labourers.

A day labourer (Journalier) has one or several engagements (Engagement), one at a time, each with
its daily rate. What this register shares with the interns' is in apps.registres.
"""

from datetime import date

from django.db import models
from django.db.models import Case, Count, F, Max, OuterRef, Q, Subquery, Value, When
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.agents.models import Agent, Contrat
from apps.core.models import NO_DELETE, BaseModel
from apps.registres.models import (
    Changement,
    DocumentPersonne,
    NonSupprimable,
    Periode,
    PeriodeQuerySet,
    Personne,
    StatutPeriode,
)

TAUX_POSITIF = "Le taux journalier doit être positif."
CHEVAUCHE = "Ce journalier a déjà un engagement du {debut} au {fin}."
ENGAGEMENT_FIGE = "Cet engagement est en cours de validation ou validé : il ne se corrige plus."
DEJA_ENGAGE = "Ce journalier a été engagé comme agent : ses engagements ne changent plus."
RELEVE_FIGE = "Un relevé soumis ne change plus et n'est jamais supprimé."
RELEVE_EN_DOUBLE = "Ce mois a déjà un relevé des journaliers."
RELEVE_PREMIER_JOUR = "Le mois d'un relevé est son premier jour."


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


class EngagementQuerySet(PeriodeQuerySet):
    def complets(self, jour: date | None = None) -> "EngagementQuerySet":
        """Also `jours_prestes` and `dernier_preste`, the days worked and the last of them, and
        `contrat`, the first day of their first contract as an agent: an engagement is over from
        then on (D16)."""
        jour = jour or timezone.localdate()
        prestes = JourPreste.objects.filter(engagement=OuterRef("pk"), preste=True).order_by()
        prestes = prestes.values("engagement")
        contrats = Contrat.objects.filter(agent=OuterRef("journalier__agent"))
        return (
            super()
            .complets(jour)
            .annotate(
                jours_prestes=Coalesce(Subquery(prestes.annotate(n=Count("pk")).values("n")), 0),
                dernier_preste=Subquery(prestes.annotate(d=Max("jour")).values("d")),
                contrat=Subquery(contrats.order_by("date_debut").values("date_debut")[:1]),
            )
            .annotate(
                statut=Case(
                    When(
                        statut__in=(StatutPeriode.A_VENIR, StatutPeriode.EN_COURS),
                        contrat__lte=jour,
                        then=Value(StatutPeriode.TERMINE),
                    ),
                    default=F("statut"),
                    output_field=models.CharField(),
                )
            )
        )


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

    objects = EngagementQuerySet.as_manager()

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


class JourPreste(NonSupprimable, BaseModel):
    """A whole day worked under an engagement (D10). An unticked day keeps its row, `preste`
    False, so the audit log shows who changed it."""

    module = "agents"

    engagement = models.ForeignKey(
        Engagement, verbose_name="engagement", on_delete=models.PROTECT, related_name="jours"
    )
    jour = models.DateField("jour")
    preste = models.BooleanField("presté", default=True)

    class Meta:
        verbose_name = "jour presté"
        verbose_name_plural = "jours prestés"
        ordering = ["jour", "pk"]
        default_permissions = NO_DELETE
        constraints = [
            models.UniqueConstraint(fields=["engagement", "jour"], name="jourpreste_unique"),
        ]

    def __str__(self):
        # The audit log shows it to readers who may not know the days (D18).
        return f"Jour presté de {self.engagement.journalier}"


class ReleveJournaliers(BaseModel):
    """One submission of a month's days worked to pay (D11, D12), as the agents' statement. Its
    lines are frozen."""

    module = "agents"

    mois = models.DateField("mois", help_text="Premier jour du mois.")
    operation = models.OneToOneField(
        "validations.Operation",
        verbose_name="opération",
        on_delete=models.PROTECT,
        related_name="releve_journaliers",
    )
    remplace = models.BooleanField("remplacé", default=False, editable=False)

    class Meta:
        verbose_name = "relevé des journaliers"
        verbose_name_plural = "relevés des journaliers"
        ordering = ["-mois", "-pk"]
        default_permissions = ("view",)
        permissions = [("soumettre_releve", "Peut soumettre le relevé des journaliers")]
        constraints = [
            models.CheckConstraint(
                condition=Q(mois__day=1),
                name="relevejournaliers_premier_jour",
                violation_error_message=RELEVE_PREMIER_JOUR,
            ),
            models.UniqueConstraint(
                fields=["mois"],
                condition=Q(remplace=False),
                name="relevejournaliers_un_par_mois",
                violation_error_message=RELEVE_EN_DOUBLE,
            ),
        ]

    def __str__(self):
        return f"Relevé des journaliers {self.mois:%m/%Y}"

    def save(self, **kwargs):
        if not self._state.adding and set(kwargs.get("update_fields") or ()) != {"remplace"}:
            raise PermissionError(RELEVE_FIGE)
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(RELEVE_FIGE)


class LigneJournalier(BaseModel):
    """The days of one engagement for one month, as submitted (D11). A line whose month comes
    before its statement's is a correction, plus or minus days (D13)."""

    module = "agents"

    releve = models.ForeignKey(
        ReleveJournaliers, verbose_name="relevé", on_delete=models.PROTECT, related_name="lignes"
    )
    engagement = models.ForeignKey(
        Engagement, verbose_name="engagement", on_delete=models.PROTECT, related_name="lignes"
    )
    mois = models.DateField("mois concerné")
    nom = models.CharField("journalier", max_length=302)
    service = models.CharField("service", max_length=255)
    tache = models.CharField("tâche", max_length=150)
    jours = models.SmallIntegerField("jours")
    taux = models.DecimalField("taux journalier (USD)", max_digits=7, decimal_places=2)
    montant = models.DecimalField("montant (USD)", max_digits=9, decimal_places=2)

    class Meta:
        verbose_name = "ligne du relevé des journaliers"
        verbose_name_plural = "lignes des relevés des journaliers"
        ordering = ["mois", "nom", "pk"]
        default_permissions = ("view",)
        constraints = [
            models.UniqueConstraint(
                fields=["releve", "engagement", "mois"], name="lignejournalier_unique"
            ),
        ]

    def __str__(self):
        return f"{self.nom} {self.mois:%m/%Y}"

    def save(self, **kwargs):
        if not self._state.adding:
            raise PermissionError(RELEVE_FIGE)
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(RELEVE_FIGE)
