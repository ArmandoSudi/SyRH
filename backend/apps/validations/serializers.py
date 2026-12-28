from django.utils import timezone
from rest_framework import serializers

from . import circuit
from .models import DEPUIS_LEUR_PAGE, EN_COURS, Decision, Operation, RegleApprobation
from .models import StatutOperation as S


def nom_agent(agent) -> str:
    return " ".join(part for part in (agent.nom, agent.postnom, agent.prenom) if part)


def nom_utilisateur(user) -> str | None:
    if user is None:
        return None
    if user.agent_id:
        return nom_agent(user.agent)
    return user.get_full_name() or user.username


class DecisionSerializer(serializers.ModelSerializer):
    etape_libelle = serializers.CharField(source="get_etape_display", read_only=True)
    resultat_libelle = serializers.CharField(source="get_resultat_display", read_only=True)
    auteur = serializers.SerializerMethodField()

    class Meta:
        model = Decision
        fields = ["id", "etape", "etape_libelle", "resultat", "resultat_libelle", "motif",
                  "approbation_incluse", "auteur", "date_creation"]  # fmt: skip
        read_only_fields = fields

    def get_auteur(self, decision) -> str | None:
        return nom_utilisateur(decision.cree_par)


class OperationSerializer(serializers.ModelSerializer):
    """One operation for the Validations page (D18, D20). The view puts in the context
    `decideurs` (the operations the user may decide on now) and `problemes` (what
    still blocks each one, such as missing pieces)."""

    type_libelle = serializers.CharField(source="get_type_operation_display", read_only=True)
    statut_libelle = serializers.CharField(source="get_statut_display", read_only=True)
    agent = serializers.SerializerMethodField()
    mois = serializers.SerializerMethodField()
    stagiaire = serializers.SerializerMethodField()
    journalier = serializers.SerializerMethodField()
    compte = serializers.SerializerMethodField()
    pret = serializers.SerializerMethodField()
    decompte = serializers.SerializerMethodField()
    bon = serializers.SerializerMethodField()
    facture = serializers.SerializerMethodField()
    exclusion = serializers.SerializerMethodField()
    inscription = serializers.SerializerMethodField()
    plan = serializers.SerializerMethodField()
    auteur = serializers.SerializerMethodField()
    etape = serializers.SerializerMethodField()
    unite = serializers.SerializerMethodField()
    jours_attente = serializers.SerializerMethodField()
    dernier_motif = serializers.SerializerMethodField()
    problemes = serializers.SerializerMethodField()
    peut_decider = serializers.SerializerMethodField()
    peut_soumettre = serializers.SerializerMethodField()

    class Meta:
        model = Operation
        fields = ["id", "type_operation", "type_libelle", "statut", "statut_libelle", "agent",
                  "mois", "stagiaire", "journalier", "compte", "pret", "decompte", "bon", "facture",
                  "exclusion", "inscription", "plan", "auteur", "etape", "unite",
                  "approbation_requise", "motif_approbation", "date_creation",
                  "date_soumission", "jours_attente", "dernier_motif", "problemes",
                  "peut_decider", "peut_soumettre"]  # fmt: skip
        read_only_fields = fields

    def get_agent(self, operation) -> dict | None:
        agent = operation.agent
        if agent is None:
            return None
        return {"id": agent.pk, "matricule": agent.matricule, "nom": nom_agent(agent)}

    def get_mois(self, operation) -> str | None:
        """The month of a statement or of a pay closing, which have no agent (days of absence for
        pay D8, pay period D13)."""
        cloture = getattr(operation, "cloture_paie", None)
        if cloture is not None:
            return cloture.periode.mois.strftime("%Y-%m")
        bascule = getattr(operation, "bascule_paie", None)
        if bascule is not None:  # the first month SyRH pays (parallel run D19)
            return bascule.mois.strftime("%Y-%m")
        releve = getattr(operation, "releve_absences", None) or getattr(
            operation, "releve_journaliers", None
        )
        return releve.mois.strftime("%Y-%m") if releve else None

    def get_stagiaire(self, operation) -> dict | None:
        """The intern of an internship or of its change (interns D5, D6)."""
        changement = getattr(operation, "changement_stage", None)
        stage = changement.stage if changement else getattr(operation, "stage", None)
        if stage is None:
            return None
        return {"id": stage.stagiaire_id, "nom": nom_agent(stage.stagiaire)}

    def get_journalier(self, operation) -> dict | None:
        """The day labourer of an engagement or of its change (day labourers D4, D5)."""
        changement = getattr(operation, "changement_engagement", None)
        engagement = (
            changement.engagement
            if changement
            else getattr(operation, "engagement_journalier", None)
        )
        if engagement is None:
            return None
        return {"id": engagement.journalier_id, "nom": nom_agent(engagement.journalier)}

    def get_compte(self, operation) -> dict | None:
        """A bank account and the one it replaces, for who opens Paie (bank transfer D7)."""
        return self.context.get("comptes", {}).get(operation.pk)

    def get_pret(self, operation) -> dict | None:
        """A loan, or the change of one, for who opens Paie (advances and loans D19)."""
        return self.context.get("prets", {}).get(operation.pk)

    def get_decompte(self, operation) -> dict | None:
        """A final settlement, for who opens Paie (final settlement D20)."""
        return self.context.get("decomptes", {}).get(operation.pk)

    def get_bon(self, operation) -> dict | None:
        """An emergency's care voucher, for who may read it (care vouchers D20)."""
        return self.context.get("bons", {}).get(operation.pk)

    def get_facture(self, operation) -> dict | None:
        """A provider's invoice, for the same ones (dispute statement D9)."""
        return self.context.get("factures", {}).get(operation.pk)

    def get_exclusion(self, operation) -> dict | None:
        """Who is excluded from medical cover, for the same ones (exclusions D3)."""
        return self.context.get("exclusions", {}).get(operation.pk)

    def get_inscription(self, operation) -> dict | None:
        """The session an agent is enrolled in (training sessions D6)."""
        return self.context.get("inscriptions", {}).get(operation.pk)

    def get_plan(self, operation) -> dict | None:
        """A training plan and its budget, for who opens Formation (training plan D5)."""
        return self.context.get("plans", {}).get(operation.pk)

    def get_auteur(self, operation) -> dict | None:
        if operation.auteur is None:
            return None
        return {"id": operation.auteur_id, "nom": nom_utilisateur(operation.auteur)}

    def get_etape(self, operation) -> str | None:
        """Where it waits: the superior's validation or the directeur's approval."""
        return {S.SOUMISE: "validation", S.A_APPROUVER: "approbation"}.get(operation.statut)

    def get_unite(self, operation) -> dict | None:
        """The author's unit today, where the operation was entered (D18)."""
        postes = self.context.get("postes")
        if postes is not None and operation.auteur_id in postes:
            poste = postes[operation.auteur_id]
        else:
            poste = circuit.poste(operation.auteur, timezone.localdate())
        if poste is None:
            return None
        return {"id": poste.unite_id, "code": poste.unite.code, "nom": poste.unite.nom}

    def get_jours_attente(self, operation) -> int | None:
        if operation.statut not in EN_COURS:
            return None
        depuis = operation.date_modification
        return (timezone.localdate() - timezone.localdate(depuis)).days

    def get_dernier_motif(self, operation) -> str | None:
        if operation.statut != S.REJETEE:
            return None
        rejets = [d for d in operation.decisions.all() if d.resultat == Decision.Resultat.REJETEE]
        return rejets[-1].motif if rejets else None

    def get_problemes(self, operation) -> list[str]:
        return self.context.get("problemes", {}).get(operation.pk, [])

    def get_peut_decider(self, operation) -> bool:
        return operation.pk in self.context.get("decideurs", set())

    def get_peut_soumettre(self, operation) -> bool:
        request = self.context.get("request")
        return bool(
            request
            and operation.auteur_id == request.user.pk
            and operation.statut in (S.BROUILLON, S.REJETEE)
            # A statement is submitted from its page, with fresh figures (D9).
            and operation.type_operation not in DEPUIS_LEUR_PAGE
        )


class OperationDetailSerializer(OperationSerializer):
    decisions = DecisionSerializer(many=True, read_only=True)

    class Meta(OperationSerializer.Meta):
        fields = [*OperationSerializer.Meta.fields, "decisions"]
        read_only_fields = fields


class RejetSerializer(serializers.Serializer):
    motif = serializers.CharField(
        allow_blank=True, error_messages={"required": "Motivez le rejet."}
    )


class RegleApprobationSerializer(serializers.ModelSerializer):
    type_libelle = serializers.CharField(source="get_type_operation_display", read_only=True)

    class Meta:
        model = RegleApprobation
        fields = ["id", "type_operation", "type_libelle", "approbation_direction_rh",
                  "date_modification"]  # fmt: skip
        read_only_fields = ["id", "type_operation", "type_libelle", "date_modification"]
