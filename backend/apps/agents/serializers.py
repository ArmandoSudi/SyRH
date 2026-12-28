from datetime import timedelta

from rest_framework import serializers

from apps.core.models import BASE_FIELDS
from apps.core.serializers import BaseModelSerializer
from apps.referentiels.models import ParametreManquant, TypeDocument
from apps.validations.models import Decision, StatutOperation

from .durees import age_au, anciennete_au, retraite_prevue
from .models import (
    Absence,
    Affectation,
    Agent,
    Classement,
    CompteBancaire,
    Conjoint,
    Contrat,
    Coordonnees,
    Distinction,
    Document,
    Enfant,
    FinDependance,
    Interim,
    Reprise,
    Sanction,
    Sortie,
    StatutAgent,
    Suspension,
    fin_de,
    validee,
)

AFFECTATION_FIELDS = [
    "id",
    "unite",
    "unite_code",
    "unite_nom",
    "unite_type",
    "fonction",
    "fonction_code",
    "fonction_nom",
    "date_effet",
    "reference_decision",  # transfers D1, D15
    "date_decision",
]
CLASSEMENT_FIELDS = [
    "id",
    "echelon",
    "echelon_numero",
    "grade",
    "grade_code",
    "grade_nom",
    "categorie_code",
    "date_effet",
    "reference_decision",  # promotions D1, D15
    "date_decision",
]


class AffectationSerializer(BaseModelSerializer):
    """One of an agent's assignments, with its unit and function (position history D19)."""

    unite_code = serializers.CharField(source="unite.code", read_only=True)
    unite_nom = serializers.CharField(source="unite.nom", read_only=True)
    unite_type = serializers.CharField(source="unite.type", read_only=True)
    fonction_code = serializers.CharField(source="fonction.code", read_only=True)
    fonction_nom = serializers.CharField(source="fonction.nom", read_only=True)

    class Meta:
        model = Affectation
        fields = [*AFFECTATION_FIELDS, *BASE_FIELDS]


class AffectationActuelleSerializer(AffectationSerializer):
    """The assignment in force today, without the base fields (position history D20)."""

    class Meta(AffectationSerializer.Meta):
        fields = AFFECTATION_FIELDS


class ClassementSerializer(BaseModelSerializer):
    """One of an agent's classifications, with the grade and catégorie of its échelon
    (position history D4, D19)."""

    echelon_numero = serializers.IntegerField(source="echelon.numero", read_only=True)
    grade = serializers.IntegerField(source="echelon.grade_id", read_only=True)
    grade_code = serializers.CharField(source="echelon.grade.code", read_only=True)
    grade_nom = serializers.CharField(source="echelon.grade.nom", read_only=True)
    categorie_code = serializers.CharField(source="echelon.grade.categorie.code", read_only=True)

    class Meta:
        model = Classement
        fields = [*CLASSEMENT_FIELDS, *BASE_FIELDS]


class ClassementActuelSerializer(ClassementSerializer):
    """The classification in force today, without the base fields (position history D20)."""

    class Meta(ClassementSerializer.Meta):
        fields = CLASSEMENT_FIELDS


class AgentSerializer(BaseModelSerializer):
    """An agent's identity, with the label of their sex (agent identity D19), and
    the assignment and classification in force today, or null (position history D20).

    Today comes from the context ("aujourdhui"), set once per request by the view;
    the rows are read from the prefetched histories.
    """

    sexe_libelle = serializers.CharField(source="get_sexe_display", read_only=True)
    statut = serializers.SerializerMethodField()
    statut_libelle = serializers.SerializerMethodField()
    affectation_actuelle = serializers.SerializerMethodField()
    classement_actuel = serializers.SerializerMethodField()

    class Meta:
        model = Agent
        fields = [
            "id",
            "matricule",
            "nom",
            "postnom",
            "prenom",
            "sexe",
            "sexe_libelle",
            "date_naissance",
            "lieu_naissance",
            "nationalite",
            "statut",
            "statut_libelle",
            "affectation_actuelle",
            "classement_actuel",
            *BASE_FIELDS,
        ]

    def get_statut(self, agent) -> str:
        """Annotated by the list's query; read from the contracts otherwise (agent list D9)."""
        statut = getattr(agent, "statut", None)
        return statut if statut is not None else agent.statut_au(self.context["aujourdhui"])

    def get_statut_libelle(self, agent) -> str:
        return StatutAgent(self.get_statut(agent)).label

    def get_affectation_actuelle(self, agent):
        row = agent.affectation_au(self.context["aujourdhui"])
        return AffectationActuelleSerializer(row).data if row else None

    def get_classement_actuel(self, agent):
        row = agent.classement_au(self.context["aujourdhui"])
        return ClassementActuelSerializer(row).data if row else None


class CoordonneesSerializer(BaseModelSerializer):
    """An agent's contact details (contact details D2, D18)."""

    class Meta:
        model = Coordonnees
        fields = [
            "adresse",
            "commune",
            "ville",
            "telephone",
            "telephone_secondaire",
            "courriel",
            "urgence_nom",
            "urgence_lien",
            "urgence_telephone",
            *BASE_FIELDS,
        ]


class ContratSerializer(BaseModelSerializer):
    """One of an agent's contracts, with its type's code and name (contract D19)."""

    type_code = serializers.CharField(source="type_contrat.code", read_only=True)
    type_nom = serializers.CharField(source="type_contrat.nom", read_only=True)

    class Meta:
        model = Contrat
        fields = [
            "id",
            "type_contrat",
            "type_code",
            "type_nom",
            "date_debut",
            "date_fin",
            "fin_periode_essai",
            *BASE_FIELDS,
        ]


class ContratEvenementSerializer(ContratSerializer):
    """A contract on the agent's timeline, without the base fields (agent summary page D6)."""

    class Meta(ContratSerializer.Meta):
        fields = ["id", "type_contrat", "type_code", "type_nom", "date_debut", "date_fin",
                  "fin_periode_essai"]  # fmt: skip


class AgentDetailSerializer(AgentSerializer):
    """One agent with their contact details, null when none were entered (contact
    details D18), their hiring date and contracts in date order (contract D19), and
    their assignments and classifications in date order (position history D19), with
    their age, seniority and contract in force on today (agent summary page D4, D7)."""

    coordonnees = serializers.SerializerMethodField()
    stagiaire = serializers.SerializerMethodField()
    journalier = serializers.SerializerMethodField()
    age = serializers.SerializerMethodField()
    anciennete = serializers.SerializerMethodField()
    contrat_actuel = serializers.SerializerMethodField()
    interim_actuel = serializers.SerializerMethodField()
    reprise_attendue = serializers.SerializerMethodField()
    date_sortie = serializers.SerializerMethodField()
    retraite_prevue = serializers.SerializerMethodField()
    engagement = serializers.SerializerMethodField()
    conjoints = serializers.SerializerMethodField()
    enfants = serializers.SerializerMethodField()
    date_engagement = serializers.DateField(read_only=True)
    contrats = ContratSerializer(many=True, read_only=True)
    affectations = AffectationSerializer(many=True, read_only=True)
    classements = ClassementSerializer(many=True, read_only=True)

    class Meta(AgentSerializer.Meta):
        fields = [
            *AgentSerializer.Meta.fields,
            "coordonnees",
            "stagiaire",
            "journalier",
            "date_engagement",
            "age",
            "anciennete",
            "contrat_actuel",
            "interim_actuel",
            "reprise_attendue",
            "date_sortie",
            "retraite_prevue",
            "engagement",
            "conjoints",
            "enfants",
            "contrats",
            "affectations",
            "classements",
        ]

    def to_representation(self, agent):
        """Contact details only for those allowed to read them, the Direction RH
        (stakeholders, 2026-11-26, Q35): for everyone else the key is absent."""
        data = super().to_representation(agent)
        request = self.context.get("request")
        if request is None or not request.user.has_perm("agents.view_coordonnees"):
            data.pop("coordonnees", None)
        return data

    def get_coordonnees(self, agent):
        try:
            coordonnees = agent.coordonnees
        except Coordonnees.DoesNotExist:
            return None
        return CoordonneesSerializer(coordonnees, context=self.context).data

    def get_stagiaire(self, agent) -> int | None:
        """The intern they were, if any (interns D17)."""
        stagiaire = getattr(agent, "stagiaire", None)
        return stagiaire and stagiaire.pk

    def get_journalier(self, agent) -> int | None:
        """The day labourer they were, if any (day labourers D15)."""
        journalier = getattr(agent, "journalier", None)
        return journalier and journalier.pk

    def get_contrat_actuel(self, agent):
        row = agent.contrat_au(self.context["aujourdhui"])
        return ContratEvenementSerializer(row).data if row else None

    def get_interim_actuel(self, agent) -> dict | None:
        """The interim the agent holds today, validated, or None (interims D15)."""
        row = (
            Interim.objects.en_vigueur(self.context["aujourdhui"])
            .filter(agent=agent)
            .select_related("agent", "unite", "fonction", "titulaire_remplace")
            .first()
        )
        return InterimSerializer(row).data if row else None

    def get_reprise_attendue(self, agent):
        """The day after the planned end of the suspension the agent is still in, or None
        (suspensions D9)."""
        jour = self.context["aujourdhui"]
        row = agent.suspension_au(jour)
        if row is None or row.date_fin >= jour:
            return None
        return row.date_fin + timedelta(days=1)

    def get_date_sortie(self, agent):
        """The last day in service once the agent is out (exit D8), or None."""
        sortie = agent.sortie_au(self.context["aujourdhui"])
        return sortie.date_sortie if sortie else None

    def get_retraite_prevue(self, agent) -> dict | None:
        """The forecast retirement (retirement forecast D12): none once out of service or
        while a retirement parameter has no value today."""
        try:
            retraite = retraite_prevue(agent, self.context["aujourdhui"])
        except ParametreManquant:
            return None
        return retraite.as_dict() if retraite else None

    def get_engagement(self, agent) -> dict | None:
        """The hiring's operation while it is not validated, else None (validation D19)."""
        contrats = sorted(agent.contrats.all(), key=lambda row: row.date_debut)
        if not contrats or validee(contrats[0]):
            return None
        return operation_json(contrats[0])

    def get_conjoints(self, agent) -> list[dict]:
        """The agent's wives, by marriage date, each with her operation and her end, if
        any (wife D10, end of dependant status D10, D12)."""
        rows = sorted(agent.conjoints.all(), key=lambda c: (c.date_mariage, c.pk))
        return [{**ConjointSerializer(row).data, "operation": operation_json(row),
                 "fin": fin_json(row)} for row in rows]  # fmt: skip

    def get_enfants(self, agent) -> list[dict]:
        """The agent's children, oldest first, with their operations, their end and the
        day they reach the age limit (children D12, end of dependant status D12)."""
        from .dependants import date_limite, limite_au

        rows = sorted(agent.enfants.all(), key=lambda e: (e.date_naissance, e.pk))
        today = self.context["aujourdhui"]
        limite = limite_au(today) if rows else None
        return [
            {**EnfantSerializer(row).data, "age": age_au(row.date_naissance, today),
             "date_limite": date_limite(row.date_naissance, limite),
             "operation": operation_json(row), "fin": fin_json(row)}
            for row in rows
        ]  # fmt: skip

    def get_age(self, agent) -> int:
        return age_au(agent.date_naissance, self.context["aujourdhui"])

    def get_anciennete(self, agent) -> dict | None:
        anciennete = anciennete_au(agent, self.context["aujourdhui"])
        return anciennete.as_dict() if anciennete else None


COMPTE_BANCAIRE_FIELDS = [
    "id", "banque", "banque_code", "banque_nom", "numero", "date_effet", "statut", "statut_libelle",
]  # fmt: skip


class CompteBancaireSerializer(BaseModelSerializer):
    """One of an agent's bank accounts, with its bank (bank account D18)."""

    banque_code = serializers.CharField(source="banque.code", read_only=True)
    banque_nom = serializers.CharField(source="banque.nom", read_only=True)
    # Bank transfer D1, D2.
    statut = serializers.SerializerMethodField()
    statut_libelle = serializers.SerializerMethodField()

    def get_statut(self, compte) -> str:
        return compte.operation.statut if compte.operation_id else StatutOperation.VALIDEE

    def get_statut_libelle(self, compte) -> str:
        return StatutOperation(self.get_statut(compte)).label

    class Meta:
        model = CompteBancaire
        fields = [*COMPTE_BANCAIRE_FIELDS, *BASE_FIELDS]


class CompteActuelSerializer(CompteBancaireSerializer):
    """The account pay goes to today, without the base fields (bank account D18)."""

    class Meta(CompteBancaireSerializer.Meta):
        fields = COMPTE_BANCAIRE_FIELDS


class ComptesBancairesSerializer(serializers.Serializer):
    """An agent's accounts in date order and the one in force today (bank account D18)."""

    comptes = CompteBancaireSerializer(source="comptes_bancaires", many=True, read_only=True)
    compte_actuel = serializers.SerializerMethodField()

    def get_compte_actuel(self, agent):
        row = agent.compte_bancaire_au(self.context["aujourdhui"])
        return CompteActuelSerializer(row).data if row else None


def nom_utilisateur(user) -> str | None:
    """A user as the screen shows them: full name, or the username without one."""
    if user is None:
        return None
    return user.get_full_name() or user.get_username()


class DocumentSerializer(BaseModelSerializer):
    """One scanned document, without its storage path or hash (document storage D20).

    The authors' names come with their ids, for the documents panel (D22).
    """

    type_document_code = serializers.CharField(source="type_document.code", read_only=True)
    type_document_nom = serializers.CharField(source="type_document.nom", read_only=True)
    confidentiel = serializers.BooleanField(source="type_document.confidentiel", read_only=True)
    cree_par_nom = serializers.SerializerMethodField()
    retire_par_nom = serializers.SerializerMethodField()

    class Meta:
        model = Document
        fields = [
            "id",
            "type_document",
            "type_document_code",
            "type_document_nom",
            "confidentiel",
            "nom_original",
            "type_mime",
            "taille",
            "date_document",
            "retire",
            "motif_retrait",
            "date_retrait",
            "retire_par",
            "retire_par_nom",
            "cree_par_nom",
            *BASE_FIELDS,
        ]
        read_only_fields = fields

    def get_cree_par_nom(self, obj) -> str | None:
        return nom_utilisateur(obj.cree_par)

    def get_retire_par_nom(self, obj) -> str | None:
        return nom_utilisateur(obj.retire_par)


class DocumentUploadSerializer(serializers.Serializer):
    """What a client sends to upload a document (document storage D18)."""

    type_document = serializers.PrimaryKeyRelatedField(queryset=TypeDocument.objects.all())
    fichier = serializers.FileField(
        allow_empty_file=True,  # create_document reports an empty file in its own words
        error_messages={"required": "Choisissez le fichier à déposer."},
    )
    date_document = serializers.DateField(required=False, allow_null=True)


class RetraitSerializer(serializers.Serializer):
    motif = serializers.CharField(allow_blank=True, trim_whitespace=True)


def piece_json(document, liens: dict[int, int]) -> dict:
    """A document as an event lists it, with the link that attaches it (documents on
    events D21)."""
    return {
        "id": document.pk,
        "lien": liens.get(document.pk),
        "nom_original": document.nom_original,
        "type_document_code": document.type_document.code,
        "type_mime": document.type_mime,
    }


class ConjointSerializer(BaseModelSerializer):
    """An agent's wife (wife D1, D10)."""

    class Meta:
        model = Conjoint
        fields = ["id", "nom", "postnom", "prenom", "date_naissance", "lieu_naissance",
                  "date_mariage", *BASE_FIELDS]  # fmt: skip


class ConjointEvenementSerializer(ConjointSerializer):
    """The wife on the agent's timeline (wife D5)."""

    class Meta(ConjointSerializer.Meta):
        fields = ["id", "nom", "postnom", "prenom", "date_naissance", "lieu_naissance",
                  "date_mariage"]  # fmt: skip


class EnfantSerializer(BaseModelSerializer):
    """An agent's child (children D1, D12)."""

    class Meta:
        model = Enfant
        fields = ["id", "nom", "postnom", "prenom", "sexe", "date_naissance", "lieu_naissance",
                  *BASE_FIELDS]  # fmt: skip


class EnfantEvenementSerializer(EnfantSerializer):
    """The child on the agent's timeline (children D6)."""

    class Meta(EnfantSerializer.Meta):
        fields = ["id", "nom", "postnom", "prenom", "sexe", "date_naissance", "lieu_naissance"]


class FinDependanceEvenementSerializer(serializers.ModelSerializer):
    """The end of a dependant's status on the timeline (end of dependant status D15)."""

    motif_libelle = serializers.CharField(source="get_motif_display", read_only=True)
    dependant = serializers.SerializerMethodField()
    lien = serializers.SerializerMethodField()

    class Meta:
        model = FinDependance
        fields = ["id", "motif", "motif_libelle", "date_fin", "dependant", "lien"]

    def get_dependant(self, row) -> str:
        d = row.dependant
        return " ".join(part for part in (d.nom, d.postnom, d.prenom) if part)

    def get_lien(self, row) -> str:
        if row.conjoint_id:
            return "Épouse"
        return "Fille" if row.enfant.sexe == "F" else "Fils"


INTERIM_FIELDS = [
    "id",
    "agent",
    "agent_matricule",
    "agent_nom",
    "unite",
    "unite_code",
    "unite_nom",
    "unite_type",
    "fonction",
    "fonction_code",
    "fonction_nom",
    "titulaire_remplace",
    "titulaire_matricule",
    "titulaire_nom",
    "date_debut",
    "date_fin",
    "reference_decision",
    "date_decision",
]


def nom_agent(agent) -> str | None:
    if agent is None:
        return None
    return " ".join(part for part in (agent.nom, agent.postnom, agent.prenom) if part)


class InterimSerializer(serializers.ModelSerializer):
    """An interim: who holds which post, replacing whom, when, on which decision
    (interims D1, D9, D14)."""

    agent_matricule = serializers.CharField(source="agent.matricule", read_only=True)
    agent_nom = serializers.SerializerMethodField()
    unite_code = serializers.CharField(source="unite.code", read_only=True)
    unite_nom = serializers.CharField(source="unite.nom", read_only=True)
    unite_type = serializers.CharField(source="unite.type", read_only=True)
    fonction_code = serializers.CharField(source="fonction.code", read_only=True)
    fonction_nom = serializers.CharField(source="fonction.nom", read_only=True)
    titulaire_matricule = serializers.CharField(
        source="titulaire_remplace.matricule", read_only=True, default=None
    )
    titulaire_nom = serializers.SerializerMethodField()

    class Meta:
        model = Interim
        fields = INTERIM_FIELDS

    def get_agent_nom(self, row) -> str | None:
        return nom_agent(row.agent)

    def get_titulaire_nom(self, row) -> str | None:
        return nom_agent(row.titulaire_remplace)


class SuspensionSerializer(serializers.ModelSerializer):
    """A period of suspension: its type and kind, dates, decision and the period it renews
    (suspensions D1, D12, D19)."""

    type_code = serializers.CharField(source="type_suspension.code", read_only=True)
    type_nom = serializers.CharField(source="type_suspension.nom", read_only=True)
    evenement = serializers.CharField(source="type_suspension.evenement", read_only=True)
    duree_max_mois = serializers.IntegerField(
        source="type_suspension.duree_max_mois", read_only=True
    )
    renouvellements_max = serializers.IntegerField(
        source="type_suspension.renouvellements_max", read_only=True
    )

    class Meta:
        model = Suspension
        fields = ["id", "type_suspension", "type_code", "type_nom", "evenement",
                  "duree_max_mois", "renouvellements_max", "date_debut", "date_fin",
                  "renouvelle", "reference_decision", "date_decision"]  # fmt: skip


class RepriseSerializer(serializers.ModelSerializer):
    """A reprise de service and the period it ends (suspensions D1, D8, D12)."""

    type_nom = serializers.CharField(source="suspension.type_suspension.nom", read_only=True)
    suspension_debut = serializers.DateField(source="suspension.date_debut", read_only=True)

    class Meta:
        model = Reprise
        fields = ["id", "suspension", "type_nom", "suspension_debut", "date_reprise",
                  "reference_decision", "date_decision"]  # fmt: skip


class SortieSerializer(serializers.ModelSerializer):
    """An exit: its reason with its flags, last day and decision (exit D1, D15)."""

    motif_code = serializers.CharField(source="motif.code", read_only=True)
    motif_nom = serializers.CharField(source="motif.nom", read_only=True)
    retraite = serializers.BooleanField(source="motif.retraite", read_only=True)
    deces = serializers.BooleanField(source="motif.deces", read_only=True)

    class Meta:
        model = Sortie
        fields = ["id", "motif", "motif_code", "motif_nom", "retraite", "deces", "date_sortie",
                  "reference_decision", "date_decision"]  # fmt: skip


class SanctionSerializer(serializers.ModelSerializer):
    """A sanction: its type with its rules, date, reason, deduction or end, decision
    (sanctions and distinctions D4, D15)."""

    type_code = serializers.CharField(source="type.code", read_only=True)
    type_nom = serializers.CharField(source="type.nom", read_only=True)
    retenue = serializers.BooleanField(source="type.retenue", read_only=True)
    datee = serializers.BooleanField(source="type.datee", read_only=True)
    fin_retenue = serializers.DateField(read_only=True)

    class Meta:
        model = Sanction
        fields = ["id", "type", "type_code", "type_nom", "retenue", "datee", "date_effet",
                  "motif", "taux_retenue", "mois_retenue", "fin_retenue", "date_fin",
                  "reference_decision", "date_decision"]  # fmt: skip


class DistinctionSerializer(serializers.ModelSerializer):
    """A distinction: its type, date, reason, amount and decision (D5, D15)."""

    type_code = serializers.CharField(source="type.code", read_only=True)
    type_nom = serializers.CharField(source="type.nom", read_only=True)
    avec_montant = serializers.BooleanField(source="type.montant", read_only=True)

    class Meta:
        model = Distinction
        fields = ["id", "type", "type_code", "type_nom", "avec_montant", "date_effet", "motif",
                  "montant", "reference_decision", "date_decision"]  # fmt: skip


class AbsenceSerializer(serializers.ModelSerializer):
    """An absence: its type with its rules, dates, actual end and length in calendar days,
    reason, status and cancellation (absences D1, D2, D12 to D14)."""

    type_code = serializers.CharField(source="type.code", read_only=True)
    type_nom = serializers.CharField(source="type.nom", read_only=True)
    effet_paie = serializers.CharField(source="type.effet_paie", read_only=True)
    nature = serializers.CharField(source="type.nature", read_only=True)
    avec_validation = serializers.BooleanField(source="type.avec_validation", read_only=True)
    piece_exigee = serializers.CharField(read_only=True)
    fin_effective = serializers.DateField(read_only=True)
    duree = serializers.IntegerField(read_only=True)
    statut = serializers.CharField(read_only=True)
    statut_libelle = serializers.SerializerMethodField()
    annule_par_nom = serializers.SerializerMethodField()

    class Meta:
        model = Absence
        fields = ["id", "type", "type_code", "type_nom", "effet_paie", "nature",
                  "avec_validation", "piece_exigee", "date_debut", "date_fin", "date_fin_reelle",
                  "fin_effective", "duree", "motif", "statut", "statut_libelle", "date_annulation",
                  "motif_annulation", "annule_par_nom"]  # fmt: skip

    def get_statut_libelle(self, row) -> str:
        from .models import StatutAbsence

        return StatutAbsence(row.statut).label

    def get_annule_par_nom(self, row) -> str | None:
        user = row.annule_par if row.annule_par_id else None
        return (user.get_full_name() or user.username) if user else None


DETAILS_EVENEMENT = {
    "contrat": ContratEvenementSerializer,
    "affectation": AffectationActuelleSerializer,
    "classement": ClassementActuelSerializer,
    "conjoint": ConjointEvenementSerializer,
    "enfant": EnfantEvenementSerializer,
    "findependance": FinDependanceEvenementSerializer,
    "interim": InterimSerializer,
    "suspension": SuspensionSerializer,
    "reprise": RepriseSerializer,
    "sortie": SortieSerializer,
    "sanction": SanctionSerializer,
    "distinction": DistinctionSerializer,
    "absence": AbsenceSerializer,
}


def fin_json(dependant) -> dict | None:
    """A dependant's end with its operation, whatever its status, or None (D12)."""
    fin = fin_de(dependant)
    if fin is None:
        return None
    return {"id": fin.pk, "motif": fin.motif, "motif_libelle": fin.get_motif_display(),
            "date_fin": fin.date_fin, "operation": operation_json(fin)}  # fmt: skip


def operation_json(row, motifs: dict[int, str] | None = None) -> dict | None:
    """The operation of an event row (validation workflow D19): None for rows entered
    before the workflow, which count as validated. `motifs` maps rejected operations
    to their last reason; without it the reason is read here."""
    operation = row.operation if row.operation_id else None
    if operation is None:
        return None
    motif = None
    if operation.statut == StatutOperation.REJETEE:
        if motifs is not None:
            motif = motifs.get(operation.pk)
        else:
            motif = derniers_motifs([operation.pk]).get(operation.pk)
    return {
        "id": operation.pk,
        "type_operation": operation.type_operation,
        "statut": operation.statut,
        "statut_libelle": operation.get_statut_display(),
        "auteur": operation.auteur_id,
        "dernier_motif": motif,
    }


def derniers_motifs(operations: list[int]) -> dict[int, str]:
    """The last rejection reason of each operation, in one query."""
    motifs: dict[int, str] = {}
    rows = Decision.objects.filter(operation_id__in=operations, resultat="rejetee").order_by(
        "date_creation", "id"
    )
    for operation_id, motif in rows.values_list("operation_id", "motif"):
        motifs[operation_id] = motif
    return motifs


def etat_json(etat, motifs: dict[int, str] | None = None) -> dict:
    """One event with its required pieces and status (documents on events D21), the
    fields of what it records (agent summary page D6) and its operation (validation
    workflow D19)."""
    evenement = etat.evenement
    return {
        "cle": evenement.cle,
        "modele": evenement.modele,
        "id": evenement.objet.pk,
        "evenement": evenement.evenement,
        "evenement_libelle": evenement.evenement_libelle,
        "date": evenement.date.isoformat(),
        "libelle": evenement.libelle,
        "details": DETAILS_EVENEMENT[evenement.modele](evenement.objet).data,
        "complet": etat.complet,
        "manquantes": etat.manquantes,
        "pieces": [
            {
                "code": piece.code,
                "nom": piece.nom,
                "obligatoire": piece.obligatoire,
                "satisfaite": piece.satisfaite,
                "documents": [piece_json(doc, etat.liens) for doc in piece.documents],
                "confidentielles": piece.confidentielles,
            }
            for piece in etat.pieces
        ],
        "autres": [piece_json(doc, etat.liens) for doc in etat.autres],
        "autres_confidentielles": etat.autres_confidentielles,
        "operation": operation_json(evenement.objet, motifs),
    }


class JoindreSerializer(serializers.Serializer):
    document = serializers.IntegerField(
        error_messages={"required": "Choisissez la pièce à joindre."}
    )
