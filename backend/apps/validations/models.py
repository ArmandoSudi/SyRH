"""The validation workflow (roadmap 2.11). See specs/2026-11-26-validation-workflow.

An Operation is one entry to validate: a hiring, a renewal, a mutation... It moves
from brouillon to soumise, then a_approuver when the Direction RH must approve its
kind, then validee; soumise and a_approuver may end in rejetee, and a rejected
operation is corrected and submitted again (D6, D7). Every step is a Decision,
never changed or deleted. Who may decide is computed when read (circuit.py, D4).
"""

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.core.models import NO_DELETE, BaseModel

DECISION_FIGEE = "Une décision n'est jamais modifiée ni supprimée."


class TypeOperation(models.TextChoices):
    """The kinds of operation under the workflow; the values are those of
    referentiels.Evenement. Later phases add theirs (dependants, absences...)."""

    ENGAGEMENT = "engagement", "Engagement"
    RENOUVELLEMENT = "renouvellement", "Renouvellement de contrat"
    AVANCEMENT = "avancement", "Avancement d'échelon"
    PROMOTION = "promotion", "Promotion"
    MUTATION = "mutation", "Mutation ou changement de fonction"
    INTERIM = "interim", "Intérim"  # interims D8
    DISPONIBILITE = "disponibilite", "Mise en disponibilité"  # suspensions D11
    DETACHEMENT = "detachement", "Détachement"
    REPRISE = "reprise", "Reprise de service"
    SANCTION = "sanction", "Sanction"  # sanctions and distinctions D12
    DISTINCTION = "distinction", "Distinction"
    SORTIE = "sortie", "Sortie"  # exit D13
    ABSENCE = "absence", "Absence"  # absences D1, D9
    SOLDE_CONGE = "solde_conge", "Solde initial de congé"  # annual leave D10
    RELEVE_ABSENCES = "releve_absences", "Relevé du mois"  # days of absence for pay D8
    HEURES_SUP = "heures_sup", "Heures supplémentaires"  # overtime D10
    STAGE = "stage", "Stage"  # interns D5
    CHANGEMENT_STAGE = "changement_stage", "Prolongation ou fin de stage"  # interns D6
    JOURNALIER = "journalier", "Engagement d'un journalier"  # day labourers D4
    CHANGEMENT_JOURNALIER = "changement_journalier", "Prolongation ou fin d'engagement"  # D5
    RELEVE_JOURNALIERS = "releve_journaliers", "Relevé des journaliers"  # D11
    CLOTURE_PAIE = "cloture_paie", "Clôture de la paie"  # pay period D5
    BASCULE_PAIE = "bascule_paie", "Bascule vers la paie de SyRH"  # parallel run D18
    COMPTE_BANCAIRE = "compte_bancaire", "Compte bancaire"  # bank transfer D1
    PRET = "pret", "Prêt ou avance"  # advances and loans D1
    CHANGEMENT_PRET = "changement_pret", "Changement d'un prêt"  # advances and loans D13
    DECOMPTE_FINAL = "decompte_final", "Décompte final"  # final settlement D1
    BON_URGENCE = "bon_urgence", "Bon d'urgence"  # care vouchers D15
    FACTURE_SOINS = "facture_soins", "Facture de soins"  # dispute statement D3
    EXCLUSION_SOINS = "exclusion_soins", "Exclusion des soins"  # exclusions D3
    # training sessions D6
    INSCRIPTION_FORMATION = "inscription_formation", "Inscription à une formation"
    PLAN_FORMATION = "plan_formation", "Plan de formation"  # training plan D5
    MARIAGE = "mariage", "Mariage"  # wife D5
    NAISSANCE = "naissance", "Naissance"  # children D6
    FIN_DEPENDANCE = "fin_dependance", "Fin de qualité de dépendant"  # end of status D6


# Promotions D3, D8: the operation types of a classification change.
CHANGEMENTS_CLASSEMENT = (TypeOperation.PROMOTION, TypeOperation.AVANCEMENT)
# Transfers D2, D7: a transfer and a function change are one type.
CHANGEMENTS_AFFECTATION = (TypeOperation.MUTATION,)
# Interims D7, D8.
INTERIMS = (TypeOperation.INTERIM,)
# Suspensions D5, D11.
SUSPENSIONS = (TypeOperation.DISPONIBILITE, TypeOperation.DETACHEMENT)
REPRISES = (TypeOperation.REPRISE,)
# Exit D4, D13.
SORTIES = (TypeOperation.SORTIE,)
# Sanctions and distinctions D12.
SANCTIONS = (TypeOperation.SANCTION,)
DISTINCTIONS = (TypeOperation.DISTINCTION,)
# Absences D9.
ABSENCES = (TypeOperation.ABSENCE,)
# Annual leave D10.
SOLDES_CONGE = (TypeOperation.SOLDE_CONGE,)
# Interns D5, D6.
STAGES = (TypeOperation.STAGE, TypeOperation.CHANGEMENT_STAGE)
# Day labourers D4, D5.
JOURNALIERS = (TypeOperation.JOURNALIER, TypeOperation.CHANGEMENT_JOURNALIER)
# The month's statements, submitted from their page with fresh figures (days of absence for pay
# D9, day labourers D12).
RELEVES = (TypeOperation.RELEVE_ABSENCES, TypeOperation.RELEVE_JOURNALIERS)
# Closing a month of pay (pay period D5).
CLOTURES_PAIE = (TypeOperation.CLOTURE_PAIE,)
# A bank account, corrected from « Paie › Comptes bancaires » (bank transfer D4).
COMPTES_BANCAIRES = (TypeOperation.COMPTE_BANCAIRE,)
# A loan and its changes, corrected from « Paie › Prêts et avances » (advances and loans D5).
PRETS = (TypeOperation.PRET, TypeOperation.CHANGEMENT_PRET)
# A final settlement, corrected from « Paie › Décomptes finals » (final settlement D5).
DECOMPTES = (TypeOperation.DECOMPTE_FINAL,)
# The end of the parallel run, submitted from « Paie › Double paie » (parallel run D18).
BASCULES_PAIE = (TypeOperation.BASCULE_PAIE,)
# A care voucher issued after an emergency, corrected from « Social › Bons de soins » (care
# vouchers D15, D16).
BONS_URGENCE = (TypeOperation.BON_URGENCE,)
# Operations about care: read by who opens Social, their author and who decides on them (care
# vouchers D20), and audited under Social (D21).
FACTURES_SOINS = (TypeOperation.FACTURE_SOINS,)
EXCLUSIONS_SOINS = (TypeOperation.EXCLUSION_SOINS,)
RESERVEES_AU_SOCIAL = (*BONS_URGENCE, *FACTURES_SOINS, *EXCLUSIONS_SOINS)
# An agent enrolled in a session, from « Formation › Sessions » (training sessions D6).
INSCRIPTIONS_FORMATION = (TypeOperation.INSCRIPTION_FORMATION,)
# A year's training plan, from « Formation › Plan et budget » (training plan D5).
PLANS_FORMATION = (TypeOperation.PLAN_FORMATION,)
# Submitted from their own page, never from « Validations ».
DEPUIS_LEUR_PAGE = (
    *RELEVES,
    *CLOTURES_PAIE,
    *BASCULES_PAIE,
    *COMPTES_BANCAIRES,
    *PRETS,
    *DECOMPTES,
    *BONS_URGENCE,
    *FACTURES_SOINS,
    *EXCLUSIONS_SOINS,
    *INSCRIPTIONS_FORMATION,
    *PLANS_FORMATION,
)
# About a month, an intern, a day labourer or a provider's invoice, not an agent.
SANS_AGENT = (
    *RELEVES,
    *CLOTURES_PAIE,
    *BASCULES_PAIE,
    *STAGES,
    *JOURNALIERS,
    *FACTURES_SOINS,
    *PLANS_FORMATION,
)


class StatutOperation(models.TextChoices):
    BROUILLON = "brouillon", "Brouillon"
    SOUMISE = "soumise", "Soumise"
    A_APPROUVER = "a_approuver", "À approuver"
    VALIDEE = "validee", "Validée"
    REJETEE = "rejetee", "Rejetée"


EN_COURS = (StatutOperation.SOUMISE, StatutOperation.A_APPROUVER)
MODIFIABLES = (StatutOperation.BROUILLON, StatutOperation.REJETEE)


class Operation(BaseModel):
    """One entry under the workflow, about one agent (D6); a kind in SANS_AGENT has none."""

    module = "agents"

    type_operation = models.CharField(
        "type d'opération", max_length=30, choices=TypeOperation.choices
    )
    agent = models.ForeignKey(
        "agents.Agent",
        verbose_name="agent",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="operations",
        help_text="Vide pour une opération qui porte sur un mois, un stagiaire ou un journalier.",
    )
    statut = models.CharField(
        "statut", max_length=20, choices=StatutOperation.choices, default=StatutOperation.BROUILLON
    )
    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="auteur",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="operations",
        help_text="Celui qui a saisi l'opération : lui seul la soumet, il ne la valide jamais.",
    )
    approbation_requise = models.BooleanField(
        "approbation de la Direction RH",
        default=False,
        help_text="Lue sur la règle de son type au moment de la soumission (D9).",
    )
    motif_approbation = models.CharField(
        "motif de l'approbation",
        max_length=200,
        blank=True,
        help_text="Pourquoi la Direction RH approuve hors de la règle du type, par exemple un "
        "congé au-delà du solde (congé annuel D11).",
    )
    date_soumission = models.DateTimeField("date de soumission", null=True, blank=True)

    class Meta:
        verbose_name = "opération à valider"
        verbose_name_plural = "opérations à valider"
        ordering = ["-date_creation", "-id"]
        default_permissions = NO_DELETE
        # D18: the Suivi tab, every pending operation, for the Direction RH.
        permissions = [("suivre_operations", "Suivre toutes les opérations en attente")]
        constraints = [
            models.CheckConstraint(
                condition=Q(statut__in=StatutOperation.values),
                name="operation_statut_valide",
                violation_error_message="Statut inconnu.",
            ),
            models.CheckConstraint(
                condition=Q(type_operation__in=TypeOperation.values),
                name="operation_type_valide",
                violation_error_message="Type d'opération inconnu.",
            ),
            models.CheckConstraint(
                condition=Q(type_operation__in=SANS_AGENT, agent__isnull=True)
                | (~Q(type_operation__in=SANS_AGENT) & Q(agent__isnull=False)),
                name="operation_agent_selon_type",
                violation_error_message="Cette opération doit porter sur un agent.",
            ),
        ]

    @property
    def audit_module(self) -> str:
        return "social" if self.type_operation in RESERVEES_AU_SOCIAL else ""

    def __str__(self):
        objet = self.agent.matricule if self.agent_id else f"n° {self.pk or '?'}"
        return f"{self.get_type_operation_display()} — {objet} ({self.get_statut_display()})"

    def delete(self, *args, **kwargs):
        raise PermissionError("Une opération n'est jamais supprimée.")


class Decision(BaseModel):
    """One step of an operation: its submission, validation, approval or rejection,
    with its author (cree_par) and time (date_creation). Never changed (D6)."""

    module = "agents"

    class Etape(models.TextChoices):
        SOUMISSION = "soumission", "Soumission"
        VALIDATION = "validation", "Validation"
        APPROBATION = "approbation", "Approbation de la Direction RH"

    class Resultat(models.TextChoices):
        SOUMISE = "soumise", "Soumise"
        VALIDEE = "validee", "Validée"
        APPROUVEE = "approuvee", "Approuvée"
        REJETEE = "rejetee", "Rejetée"

    operation = models.ForeignKey(
        Operation, verbose_name="opération", on_delete=models.PROTECT, related_name="decisions"
    )
    etape = models.CharField("étape", max_length=20, choices=Etape.choices)
    resultat = models.CharField("résultat", max_length=20, choices=Resultat.choices)
    motif = models.TextField("motif", blank=True)
    approbation_incluse = models.BooleanField(
        "approbation incluse",
        default=False,
        help_text="Validée par un directeur : la même décision vaut approbation (D10).",
    )

    class Meta:
        verbose_name = "décision"
        verbose_name_plural = "décisions"
        ordering = ["date_creation", "id"]
        default_permissions = ("view",)
        constraints = [
            models.CheckConstraint(
                condition=~Q(resultat="rejetee") | Q(motif__regex=r"\S"),
                name="decision_rejet_motive",
                violation_error_message="Un rejet doit être motivé.",
            ),
        ]

    @property
    def audit_module(self) -> str:
        """Read with its operation: a rejection's reason may tell about care."""
        return self.operation.audit_module

    def __str__(self):
        return f"{self.get_etape_display()} : {self.get_resultat_display()}"

    def save(self, **kwargs):
        if not self._state.adding:
            raise PermissionError(DECISION_FIGEE)
        super().save(**kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(DECISION_FIGEE)


class RegleApprobation(BaseModel):
    """Whether a kind of operation also needs the Direction RH's approval (D9, Q20)."""

    module = "referentiels"

    type_operation = models.CharField(
        "type d'opération", max_length=30, choices=TypeOperation.choices, unique=True
    )
    approbation_direction_rh = models.BooleanField(
        "approbation par la Direction RH",
        default=False,
        help_text="Après la validation par le supérieur, le directeur doit encore approuver.",
    )

    class Meta:
        verbose_name = "règle d'approbation"
        verbose_name_plural = "règles d'approbation"
        ordering = ["type_operation"]
        default_permissions = ("view", "change")

    def __str__(self):
        oui = "oui" if self.approbation_direction_rh else "non"
        return f"{self.get_type_operation_display()} : approbation Direction RH {oui}"

    @classmethod
    def requise(cls, type_operation: str) -> bool:
        return cls.objects.filter(
            type_operation=type_operation, approbation_direction_rh=True
        ).exists()
