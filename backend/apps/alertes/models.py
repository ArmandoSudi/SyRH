"""Stored alerts and the run journal (alert engine D9, D11, D15).

Alerts are derived data the engine writes: they are not audited row by row (D14), the run
journal is their trace. Nothing is deleted (principle 8).
"""

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.db.models import Q
from django.utils import timezone

NON_SUPPRIMABLE = "Les alertes et le journal des calculs ne sont jamais supprimés."


class SansSuppressionQuerySet(models.QuerySet):
    def delete(self):
        raise RuntimeError(NON_SUPPRIMABLE)


class SansSuppression(models.Model):
    objects = SansSuppressionQuerySet.as_manager()

    class Meta:
        abstract = True

    def delete(self, *args, **kwargs):
        raise RuntimeError(NON_SUPPRIMABLE)


class EtatExecution(models.TextChoices):
    EN_COURS = "en_cours", "En cours"
    REUSSIE = "reussie", "Réussi"
    ECHOUEE = "echouee", "Échoué"
    IGNOREE = "ignoree", "Ignoré"


class ExecutionAlertes(SansSuppression):
    """One run of the engine (D15): the day it computed, when, its outcome, what it opened,
    marked past due and resolved per type code, its warnings and, if it failed, the error."""

    jour = models.DateField("jour calculé")
    debut = models.DateTimeField("début", default=timezone.now)
    fin = models.DateTimeField("fin", null=True, blank=True)
    etat = models.CharField(
        "état", max_length=10, choices=EtatExecution.choices, default=EtatExecution.EN_COURS
    )
    bilan = models.JSONField(
        "bilan",
        default=dict,
        blank=True,
        help_text="Par code de type : ouvertes, echues, resolues.",
    )
    avertissements = models.JSONField("avertissements", default=list, blank=True)
    erreur = models.TextField("erreur", blank=True)
    erreurs_envoi = models.JSONField(
        "erreurs d'envoi du résumé",
        default=list,
        blank=True,
        help_text="Les envois du résumé quotidien qui ont échoué lors du dernier essai.",
    )

    class Meta:
        verbose_name = "calcul des alertes"
        verbose_name_plural = "calculs des alertes"
        ordering = ["-debut", "-id"]
        default_permissions = ("view",)
        constraints = [
            models.CheckConstraint(
                condition=Q(etat__in=EtatExecution.values), name="executionalertes_etat_valide"
            ),
        ]

    def __str__(self):
        return f"Calcul du {self.jour:%d/%m/%Y} : {self.get_etat_display()}"

    @property
    def totaux(self) -> dict[str, int]:
        result = {"ouvertes": 0, "echues": 0, "resolues": 0}
        for compte in self.bilan.values():
            for cle in result:
                result[cle] += compte.get(cle, 0)
        return result


class EtatAlerte(models.TextChoices):
    OUVERTE = "ouverte", "Ouverte"
    ECHUE = "echue", "Échue"
    RESOLUE = "resolue", "Résolue"


class Alerte(SansSuppression):
    """A lead time reached for one deadline (D9): the type, the agent or the intern
    (interns D12), the row it is about, the due date and the lead time. Crossing 90
    then 30 days gives two rows.

    Open while the due date is ahead; past due (`echue`) once it has passed; resolved when
    the deadline vanished or moved, or its type was deactivated (D11).
    """

    type = models.ForeignKey(
        "referentiels.TypeAlerte",
        verbose_name="type",
        on_delete=models.PROTECT,
        related_name="alertes",
    )
    agent = models.ForeignKey(
        "agents.Agent",
        verbose_name="agent",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="alertes",
    )
    stagiaire = models.ForeignKey(
        "stagiaires.Stagiaire",
        verbose_name="stagiaire",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="alertes",
    )
    objet_type = models.ForeignKey(
        ContentType, verbose_name="type d'objet", on_delete=models.PROTECT, related_name="+"
    )
    objet_id = models.PositiveBigIntegerField("objet")
    objet = GenericForeignKey("objet_type", "objet_id")
    echeance = models.DateField("échéance")
    delai_jours = models.PositiveSmallIntegerField("délai atteint (jours)")
    etat = models.CharField(
        "état", max_length=10, choices=EtatAlerte.choices, default=EtatAlerte.OUVERTE
    )
    ouverte_le = models.DateField("ouverte le")
    fermee_le = models.DateField("fermée le", null=True, blank=True)
    execution_ouverture = models.ForeignKey(
        ExecutionAlertes,
        verbose_name="ouverte par le calcul",
        on_delete=models.PROTECT,
        related_name="alertes_ouvertes",
    )
    execution_fermeture = models.ForeignKey(
        ExecutionAlertes,
        verbose_name="fermée par le calcul",
        on_delete=models.PROTECT,
        related_name="alertes_fermees",
        null=True,
        blank=True,
    )

    class Meta:
        verbose_name = "alerte"
        verbose_name_plural = "alertes"
        ordering = ["echeance", "-delai_jours", "id"]
        default_permissions = ("view",)
        indexes = [
            models.Index(fields=["etat", "echeance"], name="alerte_etat_echeance"),
            models.Index(fields=["objet_type", "objet_id"], name="alerte_objet"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(etat__in=EtatAlerte.values), name="alerte_etat_valide"
            ),
            models.CheckConstraint(
                condition=Q(etat=EtatAlerte.OUVERTE, fermee_le__isnull=True)
                | (~Q(etat=EtatAlerte.OUVERTE) & Q(fermee_le__isnull=False)),
                name="alerte_fermee_hors_ouverte",
            ),
            models.CheckConstraint(
                condition=Q(agent__isnull=False, stagiaire__isnull=True)
                | Q(agent__isnull=True, stagiaire__isnull=False),
                name="alerte_agent_ou_stagiaire",
            ),
            models.CheckConstraint(condition=Q(delai_jours__gte=1), name="alerte_delai_positif"),
            # A resolved row does not block the same deadline coming back (D11).
            models.UniqueConstraint(
                fields=["type", "objet_type", "objet_id", "echeance", "delai_jours"],
                condition=~Q(etat=EtatAlerte.RESOLUE),
                name="alerte_unique_par_delai",
            ),
        ]

    def __str__(self):
        return f"{self.type} : échéance du {self.echeance:%d/%m/%Y} ({self.delai_jours} j)"

    @property
    def cle(self) -> tuple:
        """The deadline this row belongs to, whatever its lead time."""
        return (self.objet_type_id, self.objet_id, self.echeance)


class Vue(SansSuppression):
    """An alert seen by one user (notifications D1, D2): personal reading state, recorded once,
    never deleted nor audited (D4)."""

    alerte = models.ForeignKey(
        Alerte, verbose_name="alerte", on_delete=models.PROTECT, related_name="vues"
    )
    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="utilisateur",
        on_delete=models.PROTECT,
        related_name="alertes_vues",
    )
    vue_le = models.DateTimeField("vue le", default=timezone.now)

    class Meta:
        verbose_name = "alerte vue"
        verbose_name_plural = "alertes vues"
        default_permissions = ("view",)
        constraints = [
            models.UniqueConstraint(fields=["alerte", "utilisateur"], name="vue_unique_par_alerte")
        ]

    def __str__(self):
        return f"{self.alerte} — vue par {self.utilisateur}"


class EnvoiResume(SansSuppression):
    """A run's daily digest sent to one user (notifications D11): a retry skips them."""

    execution = models.ForeignKey(
        ExecutionAlertes,
        verbose_name="calcul",
        on_delete=models.PROTECT,
        related_name="envois_resume",
    )
    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="utilisateur",
        on_delete=models.PROTECT,
        related_name="resumes_alertes",
    )
    envoye_le = models.DateTimeField("envoyé le", default=timezone.now)

    class Meta:
        verbose_name = "résumé envoyé"
        verbose_name_plural = "résumés envoyés"
        default_permissions = ("view",)
        constraints = [
            models.UniqueConstraint(
                fields=["execution", "utilisateur"], name="envoi_resume_unique_par_calcul"
            )
        ]

    def __str__(self):
        return f"{self.execution} — résumé envoyé à {self.utilisateur}"
