"""Career changes entered by Gestion de carrière: promotions and échelon advancements
(promotions D12 to D14), transfers and function changes (transfers D13, D14).

GET   /api/agents/<agent>/classements/         the classification history, newest first
POST  /api/agents/<agent>/classements/         a promotion or an advancement; opens its
                                               operation, whose type follows the kind
PATCH /api/agents/<agent>/classements/<id>/    correct it while a draft or rejected
GET   /api/agents/<agent>/affectations/        the assignment history, newest first
POST  /api/agents/<agent>/affectations/        a transfer or a function change; opens its
                                               Mutation operation
PATCH /api/agents/<agent>/affectations/<id>/   correct it while a draft or rejected
GET   /api/agents/<agent>/interims/            the interims the agent holds or in which
                                               they are replaced, newest first
POST  /api/agents/<agent>/interims/            an interim held by the agent; opens its
                                               Intérim operation
PATCH /api/agents/<agent>/interims/<id>/       correct it while a draft or rejected
GET   /api/agents/<agent>/suspensions/         the agent's suspensions, chain by chain,
                                               newest first, each with its reprise
POST  /api/agents/<agent>/suspensions/         a suspension or a renewal; opens the
                                               operation of its type's kind
PATCH /api/agents/<agent>/suspensions/<id>/    correct it while a draft or rejected
POST  /api/agents/<agent>/reprises/            the reprise de service of a suspension
PATCH /api/agents/<agent>/reprises/<id>/       correct it while a draft or rejected
GET   /api/agents/<agent>/sortie/              the agent's exit, with the ayants droit for a
                                               death, or null
POST  /api/agents/<agent>/sortie/              record the exit; opens its Sortie operation
PATCH /api/agents/<agent>/sortie/<id>/         correct it while a draft or rejected

Every profile that reads the agent record reads the histories; Gestion de carrière
writes.
"""

from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import serializers, status
from rest_framework.response import Response

from apps.accounts.roles import module_permission
from apps.core.mixins import request_author
from apps.referentiels.models import Fonction, NiveauHierarchique, fr
from apps.validations.models import (
    CHANGEMENTS_AFFECTATION,
    CHANGEMENTS_CLASSEMENT,
    DISTINCTIONS,
    INTERIMS,
    MODIFIABLES,
    REPRISES,
    SANCTIONS,
    SORTIES,
    SUSPENSIONS,
    StatutOperation,
)

from .dependant_views import DependantPermission, DependantViewSet
from .models import (
    INTERIM_NIVEAU,
    INTERIM_PROPRE_POSTE,
    Affectation,
    Agent,
    Classement,
    Distinction,
    Interim,
    Reprise,
    Sanction,
    Sortie,
    Suspension,
    meme_grade,
    titulaire_du_poste,
    validee,
)
from .serializers import (
    AFFECTATION_FIELDS,
    CLASSEMENT_FIELDS,
    AffectationActuelleSerializer,
    ClassementActuelSerializer,
    DistinctionSerializer,
    InterimSerializer,
    RepriseSerializer,
    SanctionSerializer,
    SortieSerializer,
    SuspensionSerializer,
    derniers_motifs,
    operation_json,
)
from .validation import ajuster_type, ouvrir_operation

EN_VALIDATION = (
    "Ce changement de classement est en cours de validation ou validé : il ne se corrige plus ici."
)
PAS_UN_CHANGEMENT = "Seuls une promotion ou un avancement d'échelon se corrigent ici."
MUTATION_EN_VALIDATION = (
    "Cette mutation est en cours de validation ou validée : elle ne se corrige plus ici."
)
PAS_UNE_MUTATION = "Seules une mutation ou un changement de fonction se corrigent ici."
INTERIM_EN_VALIDATION = (
    "Cet intérim est en cours de validation ou validé : il ne se corrige plus ici."
)
PAS_UN_INTERIM = "Seul un intérim saisi dans le circuit de validation se corrige ici."
SUSPENSION_EN_VALIDATION = (
    "Cette suspension est en cours de validation ou validée : elle ne se corrige plus ici."
)
PAS_UNE_SUSPENSION = "Seule une suspension saisie dans le circuit de validation se corrige ici."
REPRISE_EN_VALIDATION = (
    "Cette reprise de service est en cours de validation ou validée : elle ne se corrige plus ici."
)
SORTIE_EN_VALIDATION = (
    "Cette sortie est en cours de validation ou validée : elle ne se corrige plus ici."
)
PAS_UNE_SORTIE = "Seule une sortie saisie dans le circuit de validation se corrige ici."
PAS_UNE_REPRISE = (
    "Seule une reprise de service saisie dans le circuit de validation se corrige ici."
)


class CarrierePermission(DependantPermission):
    """Readers of the agent record read; the model's add and change rights write."""

    def has_permission(self, request, view):
        if request.method == "GET":
            self.message = view.refus
            user = request.user
            return bool(
                user and user.is_authenticated and user.has_perm(module_permission("agents"))
            )
        return super().has_permission(request, view)


class ClassementHistoriqueSerializer(ClassementActuelSerializer):
    class Meta(ClassementActuelSerializer.Meta):
        fields = CLASSEMENT_FIELDS


class AffectationHistoriqueSerializer(AffectationActuelleSerializer):
    class Meta(AffectationActuelleSerializer.Meta):
        fields = AFFECTATION_FIELDS


def rejetee(row) -> bool:
    return bool(row.operation_id) and row.operation.statut == StatutOperation.REJETEE


class ChangementViewSet(DependantViewSet):
    """One career history: its rows, the summary of a previous row and a row's kind."""

    permission_classes = [CarrierePermission]
    select: tuple[str, ...]
    types: tuple[str, ...]
    pas_un_changement: str

    def resume(self, row) -> dict:
        raise NotImplementedError

    def genre(self, precedent, row) -> dict:
        raise NotImplementedError

    def apres_correction(self, row, author) -> None:
        """Hook after a correction is saved."""

    def rows(self, agent_pk):
        return self.model.objects.filter(agent_id=agent_pk).select_related(
            *self.select, "operation"
        )

    def historique(self, rows) -> list[dict]:
        """Each row with the one it follows and its kind: the previous row is the latest
        earlier one that is not rejected, as for the rules."""
        rows = sorted(rows, key=lambda row: row.date_effet)
        motifs = derniers_motifs([row.operation_id for row in rows if row.operation_id])
        result = []
        for i, row in enumerate(rows):
            precedent = next((o for o in reversed(rows[:i]) if not rejetee(o)), None)
            result.append({
                **self.read_serializer(row).data,
                "precedent": self.resume(precedent) if precedent else None,
                **self.genre(precedent, row),
                "operation": operation_json(row, motifs),
            })  # fmt: skip
        return list(reversed(result))

    def json(self, row) -> dict:
        return next(
            item for item in self.historique(list(self.rows(row.agent_id))) if item["id"] == row.pk
        )

    def list(self, request, agent_pk=None):
        agent = self.agent()
        return Response(self.historique(list(self.rows(agent.pk))))

    def create(self, request, agent_pk=None):
        agent = self.agent()
        data = self.write_serializer(data=request.data)
        data.is_valid(raise_exception=True)
        author = request_author(request)
        with transaction.atomic():
            row = self.model(agent=agent, cree_par=author, modifie_par=author)
            row.circuit = True  # promotions D3 to D7, transfers D2 to D9
            self.enregistrer(row, data.validated_data)
            ouvrir_operation(row, author)
        return Response(self.json(row), status=status.HTTP_201_CREATED)

    def partial_update(self, request, agent_pk=None, pk=None):
        row = get_object_or_404(
            self.model.objects.select_related("operation", "agent"), pk=pk, agent_id=agent_pk
        )
        operation = row.operation
        if operation is None or operation.type_operation not in self.types:
            raise serializers.ValidationError({"non_field_errors": [self.pas_un_changement]})
        if operation.statut not in MODIFIABLES:
            raise serializers.ValidationError({"non_field_errors": [self.en_validation]})
        data = self.write_serializer(row, data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        author = request_author(request)
        row.modifie_par = author
        with transaction.atomic():
            self.enregistrer(row, data.validated_data)
            self.apres_correction(row, author)
        return Response(self.json(row))


class ClassementViewSet(ChangementViewSet):
    model = Classement
    writable = ["echelon", "date_effet", "reference_decision", "date_decision"]
    read_serializer = ClassementHistoriqueSerializer
    refus = "Vous ne pouvez pas enregistrer de changement de classement."
    en_validation = EN_VALIDATION
    pas_un_changement = PAS_UN_CHANGEMENT
    select = ("echelon__grade__categorie",)
    types = CHANGEMENTS_CLASSEMENT

    def resume(self, row) -> dict:
        grade = row.echelon.grade
        return {"id": row.pk, "echelon": row.echelon_id, "grade": grade.pk,
                "grade_code": grade.code, "grade_nom": grade.nom,
                "echelon_numero": row.echelon.numero, "date_effet": row.date_effet}  # fmt: skip

    def genre(self, precedent, row) -> dict:
        if precedent is None:
            return {"genre": None}
        return {
            "genre": "avancement" if meme_grade(precedent.echelon, row.echelon) else "promotion"
        }

    def apres_correction(self, row, author) -> None:
        ajuster_type(row, author)  # promotions D8


class AffectationViewSet(ChangementViewSet):
    model = Affectation
    writable = ["unite", "fonction", "date_effet", "reference_decision", "date_decision"]
    read_serializer = AffectationHistoriqueSerializer
    refus = "Vous ne pouvez pas enregistrer de mutation."
    en_validation = MUTATION_EN_VALIDATION
    pas_un_changement = PAS_UNE_MUTATION
    select = ("unite", "fonction")
    types = CHANGEMENTS_AFFECTATION

    def resume(self, row) -> dict:
        return {"id": row.pk, "unite": row.unite_id, "unite_code": row.unite.code,
                "unite_nom": row.unite.nom, "fonction": row.fonction_id,
                "fonction_nom": row.fonction.nom, "date_effet": row.date_effet}  # fmt: skip

    def genre(self, precedent, row) -> dict:
        if precedent is None:
            return {"genre": None, "genre_libelle": None}
        return {"genre": "mutation", "genre_libelle": row.genre_libelle(precedent)}


class InterimViewSet(ChangementViewSet):
    """Interims (interims D13, D14): the agent's own and those in which they are the
    replaced holder, each with its role and whether it is in force today."""

    model = Interim
    writable = ["unite", "fonction", "date_debut", "date_fin", "reference_decision",
                "date_decision"]  # fmt: skip
    read_serializer = InterimSerializer
    refus = "Vous ne pouvez pas enregistrer d'intérim."
    en_validation = INTERIM_EN_VALIDATION
    pas_un_changement = PAS_UN_INTERIM
    select = ("agent", "unite", "fonction", "titulaire_remplace")
    types = INTERIMS

    def rows(self, agent_pk):
        return (
            Interim.objects.filter(Q(agent_id=agent_pk) | Q(titulaire_remplace_id=agent_pk))
            .select_related(*self.select, "operation")
            .order_by("-date_debut", "-pk")
        )

    def historique(self, rows, agent_pk=None) -> list[dict]:
        jour = timezone.localdate()
        motifs = derniers_motifs([row.operation_id for row in rows if row.operation_id])
        return [
            {
                **self.read_serializer(row).data,
                "role": "assure" if row.agent_id == agent_pk else "remplace",
                "en_cours": validee(row) and row.date_debut <= jour <= row.date_fin,
                "operation": operation_json(row, motifs),
            }
            for row in rows
        ]

    def json(self, row) -> dict:
        row = self.rows(row.agent_id).get(pk=row.pk)
        return self.historique([row], row.agent_id)[0]

    def list(self, request, agent_pk=None):
        agent = self.agent()
        return Response(self.historique(list(self.rows(agent.pk)), agent.pk))

    def titulaire(self, request, agent_pk=None):
        """GET ?unite=&fonction=&date_debut=: the holder an interim of that post would
        replace, for the dialog (interims D3, D14). The rules are the model's, checked
        again on save."""
        agent = self.agent()
        params = request.query_params
        jour = parse_date(params.get("date_debut") or "")
        fonction = Fonction.objects.filter(pk=params.get("fonction") or None).first()
        unite = params.get("unite") or None
        if jour is None or fonction is None or unite is None:
            return Response({"titulaire": None, "message": None})
        niveau = fonction.niveau_hierarchique
        if niveau is None or niveau < NiveauHierarchique.CHEF_BUREAU:
            return Response({"titulaire": None, "message": INTERIM_NIVEAU})
        row = titulaire_du_poste(unite, fonction, jour)
        if row is None:
            return Response({"titulaire": None, "message": None})
        if row.agent_id == agent.pk:
            return Response(
                {"titulaire": None, "message": INTERIM_PROPRE_POSTE.format(jour=fr(jour))}
            )
        titulaire = row.agent
        return Response({
            "titulaire": {"id": titulaire.pk, "matricule": titulaire.matricule,
                          "nom": " ".join(p for p in (titulaire.nom, titulaire.postnom,
                                                       titulaire.prenom) if p)},
            "message": None,
        })  # fmt: skip


def chaines_json(agent, jour, motifs) -> list[dict]:
    """The agent's suspensions grouped by chain, newest chain first, its periods in order,
    with its reprise and today's state (suspensions D9, D19)."""
    rows = list(
        Suspension.objects.filter(agent=agent)
        .select_related("type_suspension", "operation", "renouvelle")
        .order_by("date_debut", "pk")
    )
    reprises = {
        r.suspension_id: r
        for r in Reprise.objects.filter(agent=agent).select_related(
            "suspension__type_suspension", "operation"
        )
    }
    suivant = {row.renouvelle_id: row for row in rows if row.renouvelle_id}
    en_cours_id = getattr(agent.suspension_au(jour), "pk", None)
    chaines = []
    for premier in (row for row in rows if not row.renouvelle_id):
        periodes, row = [], premier
        while row is not None:
            periodes.append(row)
            row = suivant.get(row.pk)
        dernier = periodes[-1]
        reprise = next((reprises[p.pk] for p in reversed(periodes) if p.pk in reprises), None)
        en_cours = en_cours_id in {p.pk for p in periodes}
        attendue = en_cours and dernier.date_fin < jour
        chaines.append({
            "id": premier.pk,
            "evenement": premier.type_suspension.evenement,
            "type_nom": premier.type_suspension.nom,
            "periodes": [
                {**SuspensionSerializer(p).data, "operation": operation_json(p, motifs)}
                for p in periodes
            ],
            "reprise": reprise and {
                **RepriseSerializer(reprise).data, "operation": operation_json(reprise, motifs)
            },
            "en_cours": en_cours,
            "reprise_attendue": (dernier.date_fin + timedelta(days=1)) if attendue else None,
        })  # fmt: skip
    return list(reversed(chaines))


class SuspensionViewSet(ChangementViewSet):
    """Suspensions and renewals (suspensions D18, D19)."""

    model = Suspension
    writable = ["type_suspension", "date_debut", "date_fin", "renouvelle",
                "reference_decision", "date_decision"]  # fmt: skip
    read_serializer = SuspensionSerializer
    refus = "Vous ne pouvez pas enregistrer de suspension."
    en_validation = SUSPENSION_EN_VALIDATION
    pas_un_changement = PAS_UNE_SUSPENSION
    select = ("type_suspension",)
    types = SUSPENSIONS

    def json(self, row) -> dict:
        row = Suspension.objects.select_related("type_suspension", "operation").get(pk=row.pk)
        return {**SuspensionSerializer(row).data, "operation": operation_json(row)}

    def list(self, request, agent_pk=None):
        agent = self.agent()
        ids = list(
            Suspension.objects.filter(agent=agent).values_list("operation_id", flat=True)
        ) + list(Reprise.objects.filter(agent=agent).values_list("operation_id", flat=True))
        motifs = derniers_motifs([i for i in ids if i])
        return Response(chaines_json(agent, timezone.localdate(), motifs))


class RepriseViewSet(ChangementViewSet):
    """The reprise de service (suspensions D8, D18)."""

    model = Reprise
    writable = ["suspension", "date_reprise", "reference_decision", "date_decision"]
    read_serializer = RepriseSerializer
    refus = "Vous ne pouvez pas enregistrer de reprise de service."
    en_validation = REPRISE_EN_VALIDATION
    pas_un_changement = PAS_UNE_REPRISE
    select = ("suspension__type_suspension",)
    types = REPRISES

    def json(self, row) -> dict:
        row = Reprise.objects.select_related("suspension__type_suspension", "operation").get(
            pk=row.pk
        )
        return {**RepriseSerializer(row).data, "operation": operation_json(row)}


def ayants_droit(sortie) -> list[dict]:
    """For a death, the wife and children who were dependants on its date (exit D12)."""
    if not sortie.motif.deces:
        return []
    agent = Agent.objects.get(pk=sortie.agent_id)
    jour = sortie.date_sortie
    rows = []
    conjoint = agent.conjoint_a_charge(jour)
    if conjoint is not None:
        rows.append({"lien": "Épouse", "id": conjoint.pk, "date_naissance": conjoint.date_naissance,
                     "nom": " ".join(p for p in (conjoint.nom, conjoint.postnom, conjoint.prenom)
                                     if p)})  # fmt: skip
    for enfant in agent.enfants_a_charge(jour):
        rows.append({"lien": "Fille" if enfant.sexe == "F" else "Fils", "id": enfant.pk,
                     "date_naissance": enfant.date_naissance,
                     "nom": " ".join(p for p in (enfant.nom, enfant.postnom, enfant.prenom)
                                     if p)})  # fmt: skip
    return rows


class SortieViewSet(ChangementViewSet):
    """The agent's exit (exit D14, D15)."""

    model = Sortie
    writable = ["motif", "date_sortie", "reference_decision", "date_decision"]
    read_serializer = SortieSerializer
    refus = "Vous ne pouvez pas enregistrer de sortie."
    en_validation = SORTIE_EN_VALIDATION
    pas_un_changement = PAS_UNE_SORTIE
    select = ("motif",)
    types = SORTIES

    def json(self, row) -> dict:
        row = Sortie.objects.select_related("motif", "operation").get(pk=row.pk)
        return {**SortieSerializer(row).data, "operation": operation_json(row),
                "ayants_droit": ayants_droit(row)}  # fmt: skip

    def list(self, request, agent_pk=None):
        agent = self.agent()
        row = Sortie.objects.filter(agent=agent).first()
        if row is None:  # DRF renders None as an empty body: send a JSON null
            return JsonResponse(None, safe=False)
        return Response(self.json(row))


SANCTION_EN_VALIDATION = (
    "Cette sanction est en cours de validation ou validée : elle ne se corrige plus ici."
)
DISTINCTION_EN_VALIDATION = (
    "Cette distinction est en cours de validation ou validée : elle ne se corrige plus ici."
)
PAS_UNE_SANCTION = "Seule une sanction saisie dans le circuit de validation se corrige ici."
PAS_UNE_DISTINCTION = "Seule une distinction saisie dans le circuit de validation se corrige ici."


class SanctionPermission(CarrierePermission):
    """Sanctions D14: read by the holders of view_sanction only (the profiles opening
    Carrière); written like every career event."""

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if request.method == "GET" and not request.user.has_perm("agents.view_sanction"):
            self.message = "Vous ne pouvez pas consulter les sanctions."
            return False
        return True


class DecisionAgentViewSet(ChangementViewSet):
    """Sanctions and distinctions (D13 to D15): the agent's rows, newest first."""

    select = ("type",)

    def rows(self, agent_pk):
        return self.model.objects.filter(agent_id=agent_pk).select_related(
            *self.select, "operation"
        )

    def historique(self, rows) -> list[dict]:
        motifs = derniers_motifs([row.operation_id for row in rows if row.operation_id])
        return [{**self.read_serializer(row).data, "operation": operation_json(row, motifs)}
                for row in rows]  # fmt: skip

    def json(self, row) -> dict:
        return self.historique([self.rows(row.agent_id).get(pk=row.pk)])[0]


class SanctionViewSet(DecisionAgentViewSet):
    model = Sanction
    permission_classes = [SanctionPermission]
    writable = ["type", "date_effet", "motif", "taux_retenue", "mois_retenue", "date_fin",
                "reference_decision", "date_decision"]  # fmt: skip
    read_serializer = SanctionSerializer
    refus = "Vous ne pouvez pas enregistrer de sanction."
    en_validation = SANCTION_EN_VALIDATION
    pas_un_changement = PAS_UNE_SANCTION
    types = SANCTIONS


class DistinctionViewSet(DecisionAgentViewSet):
    model = Distinction
    writable = ["type", "date_effet", "motif", "montant", "reference_decision", "date_decision"]
    read_serializer = DistinctionSerializer
    refus = "Vous ne pouvez pas enregistrer de distinction."
    en_validation = DISTINCTION_EN_VALIDATION
    pas_un_changement = PAS_UNE_DISTINCTION
    types = DISTINCTIONS
