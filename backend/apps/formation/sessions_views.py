"""The sessions and their participants (training sessions).

GET   /api/formation/sessions/?annee=2026       those with a day in the year, newest first
POST  /api/formation/sessions/
GET   /api/formation/sessions/<id>/             with its participants
PATCH /api/formation/sessions/<id>/             a correction
POST  /api/formation/sessions/<id>/annuler/     {motif}
POST  /api/formation/sessions/<id>/inscrire/    {agents: [id…]}, all or none
POST  /api/formation/sessions/<id>/valider/     every enrolment waiting for the reader
POST  /api/formation/sessions/<id>/resultats/   {lignes: [{id, presence, heures_suivies, resultat}]}
POST  /api/formation/inscriptions/<id>/retirer/ {motif}
POST  /api/formation/inscriptions/<id>/certificat/ multipart: intitule, fichier, type_document
GET   /api/formation/en-cours/                  the agents in training, now or soon
GET   /api/formation/agents/<agent>/            the trainings and skills of the agent's record
"""

from django.db.models import Count, Prefetch, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasModuleAccess
from apps.accounts.roles import module_permission
from apps.agents.models import Agent
from apps.core.mixins import request_author
from apps.core.serializers import BaseModelSerializer
from apps.referentiels.edition import ModelPermission
from apps.social.tarifs_views import Services
from apps.validations.serializers import nom_agent
from apps.validations.services import peut_decider

from . import resultats, sessions
from .models import (
    ACTIVES,
    SANS_RESULTAT,
    VALIDEES,
    EtatSession,
    Inscription,
    Presence,
    Resultat,
    Session,
)
from .views import obligatoires


class SessionSerializer(BaseModelSerializer):
    formation_intitule = serializers.CharField(source="formation.intitule", read_only=True)
    organisme_nom = serializers.CharField(source="organisme.nom", read_only=True)
    etat = serializers.SerializerMethodField()
    etat_libelle = serializers.SerializerMethodField()
    a_l_etranger = serializers.BooleanField(read_only=True)
    lieu = serializers.SerializerMethodField()
    inscrits = serializers.IntegerField(read_only=True)
    valides = serializers.IntegerField(read_only=True)
    a_saisir = serializers.SerializerMethodField()

    class Meta:
        model = Session
        fields = ["id", "formation", "formation_intitule", "organisme", "organisme_nom",
                  "a_distance", "ville", "pays", "lieu", "a_l_etranger", "date_debut", "date_fin",
                  "heures", "cout", "devise", "taux", "places", "etat", "etat_libelle",
                  "motif_annulation", "inscrits", "valides", "a_saisir"]  # fmt: skip
        read_only_fields = ["motif_annulation"]
        extra_kwargs = obligatoires(
            formation="Choisissez la formation.", organisme="Choisissez l'organisme.",
            ville="Indiquez la ville.", pays="Indiquez le pays.",
            date_debut="Indiquez le premier jour.", date_fin="Indiquez le dernier jour.",
            heures="Indiquez la durée.",
        )  # fmt: skip

    def get_etat(self, session) -> str:
        return session.etat().value

    def get_etat_libelle(self, session) -> str:
        return session.etat().label

    def get_lieu(self, session) -> str:
        return sessions.lieu(session)

    def get_a_saisir(self, session) -> int:
        """How many results are missing, once the session is over (training results D1)."""
        return session.sans_resultat if session.etat() == EtatSession.TERMINEE else 0


# What came of the training (training results), here and in the agent's record.
RESULTAT = ["presence", "heures_suivies", "resultat", "certificat_intitule", "certificat"]


def unite_au_debut(inscription):
    """Where the agent worked on the first day."""
    return inscription.agent.affectation_au(inscription.session.date_debut)


def certificat_json(inscription, user) -> dict | None:
    document = resultats.certificat(inscription)
    if document is None or not document.type_document.lisible_par(user):
        return None
    return {"id": document.pk, "nom": document.nom_original}


class InscriptionSerializer(serializers.ModelSerializer):
    agent_nom = serializers.SerializerMethodField()
    matricule = serializers.CharField(source="agent.matricule")
    unite = serializers.SerializerMethodField()
    statut = serializers.CharField(source="operation.statut")
    statut_libelle = serializers.CharField(source="operation.get_statut_display")
    rejet = serializers.SerializerMethodField()
    retiree = serializers.SerializerMethodField()
    certificat = serializers.SerializerMethodField()

    class Meta:
        model = Inscription
        fields = ["id", "agent", "agent_nom", "matricule", "unite", "statut", "statut_libelle",
                  "rejet", "retiree", "motif_retrait", *RESULTAT]  # fmt: skip

    def get_agent_nom(self, inscription) -> str:
        return nom_agent(inscription.agent)

    def get_unite(self, inscription) -> str | None:
        poste = unite_au_debut(inscription)
        return poste.unite.nom if poste else None

    def get_rejet(self, inscription) -> str | None:
        rejets = [d for d in inscription.operation.decisions.all() if d.resultat == "rejetee"]
        return rejets[-1].motif if rejets else None

    def get_retiree(self, inscription) -> bool:
        return inscription.date_retrait is not None

    def get_certificat(self, inscription) -> dict | None:
        return certificat_json(inscription, self.context["request"].user)


class SessionDetailSerializer(SessionSerializer):
    participants = InscriptionSerializer(source="inscriptions", many=True, read_only=True)
    a_valider = serializers.SerializerMethodField()
    types_certificat = serializers.SerializerMethodField()

    class Meta(SessionSerializer.Meta):
        fields = [*SessionSerializer.Meta.fields, "participants", "a_valider", "types_certificat"]

    def get_a_valider(self, session) -> int:
        """How many enrolments wait for the reader."""
        user = self.context["request"].user
        return sum(peut_decider(i.operation, user) for i in session.inscriptions.all())

    def get_types_certificat(self, session) -> list[dict]:
        return [{"id": t.pk, "nom": t.nom} for t in resultats.types_certificat()]


class LigneSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    presence = serializers.ChoiceField(choices=Presence.choices, allow_blank=True)
    heures_suivies = serializers.IntegerField(
        required=False, allow_null=True, min_value=0, max_value=32767
    )
    resultat = serializers.ChoiceField(choices=Resultat.choices, allow_blank=True, default="")


class ResultatsSerializer(serializers.Serializer):
    lignes = LigneSerializer(many=True)


class CertificatSerializer(serializers.Serializer):
    intitule = serializers.CharField(max_length=150, allow_blank=True, default="")
    fichier = serializers.FileField(required=False, allow_null=True, allow_empty_file=True)
    type_document = serializers.IntegerField(required=False, allow_null=True)


class FormationSuivieSerializer(serializers.ModelSerializer):
    """A line of the agent's record (training results D7)."""

    formation = serializers.CharField(source="session.formation.intitule")
    organisme = serializers.CharField(source="session.organisme.nom")
    lieu = serializers.SerializerMethodField()
    date_debut = serializers.DateField(source="session.date_debut")
    date_fin = serializers.DateField(source="session.date_fin")
    etat = serializers.SerializerMethodField()
    presence_libelle = serializers.CharField(source="get_presence_display")
    resultat_libelle = serializers.CharField(source="get_resultat_display")
    certificat = serializers.SerializerMethodField()

    class Meta:
        model = Inscription
        fields = ["id", "session", "formation", "organisme", "lieu", "date_debut", "date_fin",
                  "etat", "heures", "presence_libelle", "resultat_libelle", *RESULTAT]  # fmt: skip

    def get_lieu(self, inscription) -> str:
        return sessions.lieu(inscription.session)

    def get_etat(self, inscription) -> str:
        return inscription.session.etat().value

    def get_certificat(self, inscription) -> dict | None:
        return certificat_json(inscription, self.context["request"].user)


class FormationsAgentView(APIView):
    """GET /api/formation/agents/<agent>/: read by whoever opens the record."""

    permission_classes = [HasModuleAccess("agents")]

    def get(self, request, agent_pk):
        lues = list(resultats.de_l_agent(get_object_or_404(Agent, pk=agent_pk)))
        lignes = FormationSuivieSerializer(lues, many=True, context={"request": request})
        return Response({"formations": lignes.data, "competences": resultats.acquis(lues)})


class EnFormationView(APIView):
    """GET /api/formation/en-cours/: the trainings not over yet, for the page « Absences »
    (training and absences D6)."""

    permission_classes = [HasModuleAccess("agents")]

    def get(self, request):
        lues = sessions.en_formation(timezone.localdate())
        lues = lues.select_related(
            "agent", "session__formation", "session__organisme"
        ).prefetch_related("agent__affectations__unite")
        return Response([
            {
                "id": i.pk,
                "agent": i.agent_id,
                "agent_nom": nom_agent(i.agent),
                "matricule": i.agent.matricule,
                "unite": poste.unite.nom if (poste := unite_au_debut(i)) else None,
                "formation": i.session.formation.intitule,
                "lieu": sessions.lieu(i.session),
                "date_debut": i.session.date_debut,
                "date_fin": i.session.date_fin,
                "en_cours": i.session.etat() == EtatSession.EN_COURS,
            }
            for i in lues
        ])  # fmt: skip


class AnneeSerializer(serializers.Serializer):
    annee = serializers.IntegerField(required=False, min_value=1990, max_value=2100)


class MotifSerializer(serializers.Serializer):
    motif = serializers.CharField(allow_blank=True, default="", max_length=255)


class AgentsSerializer(serializers.Serializer):
    agents = serializers.PrimaryKeyRelatedField(
        queryset=Agent.objects.all(), many=True,
        error_messages={"required": sessions.AUCUN_AGENT},
    )  # fmt: skip


def _depuis_session(condition: Q) -> Q:
    """A condition on an enrolment, read from its session."""
    return Q(*(
        _depuis_session(c) if isinstance(c, Q) else (f"inscriptions__{c[0]}", c[1])
        for c in condition.children
    ))  # fmt: skip


INSCRIPTIONS = Inscription.objects.select_related(
    "agent", "session", "operation__auteur", "certificat__type_document"
).prefetch_related("operation__decisions", "agent__affectations__unite")


class SessionPermission(ModelPermission):
    """Validating is for who may decide, whatever their rights to write: the Direction RH approves
    from the session (training plan D12)."""

    def has_permission(self, request, view):
        if view.action == "valider_inscriptions":
            user = request.user
            return bool(user.is_authenticated and user.has_perm(module_permission(view.MODULE)))
        return super().has_permission(request, view)


class SessionViewSet(Services, mixins.ListModelMixin, mixins.RetrieveModelMixin,
                     viewsets.GenericViewSet):  # fmt: skip
    MODULE = "formation"
    permission_classes = [SessionPermission]
    pagination_class = None
    # Counting drops the model's order.
    queryset = (
        Session.objects.select_related("formation", "organisme")
        .order_by(*Session._meta.ordering)
        .annotate(
            inscrits=Count("inscriptions", filter=_depuis_session(ACTIVES)),
            valides=Count("inscriptions", filter=_depuis_session(VALIDEES)),
            sans_resultat=Count("inscriptions", filter=_depuis_session(SANS_RESULTAT)),
        )
    )

    def get_serializer_class(self):
        return SessionSerializer if self.action == "list" else SessionDetailSerializer

    def get_queryset(self):
        if self.action != "list":
            return super().get_queryset().prefetch_related(Prefetch("inscriptions", INSCRIPTIONS))
        annee = self.valider(AnneeSerializer, self.request.query_params).get(
            "annee", timezone.localdate().year
        )
        return super().get_queryset().filter(date_debut__year__lte=annee, date_fin__year__gte=annee)

    def rendre(self, session, code=status.HTTP_200_OK) -> Response:
        return Response(self.get_serializer(self.get_queryset().get(pk=session.pk)).data, code)

    def enregistrer(self, request, session) -> Session:
        lue = SessionSerializer(session, data=request.data, partial=session is not None)
        lue.is_valid(raise_exception=True)
        return self.faire(
            sessions.enregistrer, request_author(request), session, **lue.validated_data
        )

    def create(self, request):
        return self.rendre(self.enregistrer(request, None), status.HTTP_201_CREATED)

    def partial_update(self, request, pk=None):
        return self.rendre(self.enregistrer(request, self.get_object()))

    @action(detail=True, methods=["post"])
    def annuler(self, request, pk=None):
        motif = self.valider(MotifSerializer, request.data)["motif"]
        session = self.get_object()
        self.faire(sessions.annuler, session, motif, request_author(request))
        return self.rendre(session)

    @action(detail=True, methods=["post"])
    def inscrire(self, request, pk=None):
        agents = self.valider(AgentsSerializer, request.data)["agents"]
        session = self.get_object()
        self.faire(sessions.inscrire, session, agents, request_author(request))
        return self.rendre(session, status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="valider", url_name="valider")
    def valider_inscriptions(self, request, pk=None):
        session = self.get_object()
        self.faire(sessions.valider, session, request_author(request))
        return self.rendre(session)

    @action(detail=True, methods=["post"], url_path="resultats", url_name="resultats")
    def saisir(self, request, pk=None):
        lignes = self.valider(ResultatsSerializer, request.data)["lignes"]
        session = self.get_object()
        self.faire(resultats.enregistrer, session, lignes, request_author(request))
        return self.rendre(session)


class InscriptionViewSet(Services, viewsets.GenericViewSet):
    MODULE = "formation"
    permission_classes = [ModelPermission]
    queryset = Inscription.objects.select_related("session")

    @action(detail=True, methods=["post"])
    def retirer(self, request, pk=None):
        motif = self.valider(MotifSerializer, request.data)["motif"]
        self.faire(sessions.retirer, self.get_object(), motif, request_author(request))
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"])
    def certificat(self, request, pk=None):
        champs = self.valider(CertificatSerializer, request.data)
        self.faire(resultats.joindre, self.get_object(), request_author(request), **champs)
        return Response(status=status.HTTP_204_NO_CONTENT)
