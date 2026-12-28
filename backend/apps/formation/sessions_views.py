"""The sessions and their participants (training sessions).

GET   /api/formation/sessions/?annee=2026       those with a day in the year, newest first
POST  /api/formation/sessions/
GET   /api/formation/sessions/<id>/             with its participants
PATCH /api/formation/sessions/<id>/             a correction
POST  /api/formation/sessions/<id>/annuler/     {motif}
POST  /api/formation/sessions/<id>/inscrire/    {agents: [id…]}, all or none
POST  /api/formation/sessions/<id>/valider/     every enrolment waiting for the reader
POST  /api/formation/inscriptions/<id>/retirer/ {motif}
"""

from django.db.models import Count, Prefetch, Q
from django.utils import timezone
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.agents.models import Agent
from apps.core.mixins import request_author
from apps.core.serializers import BaseModelSerializer
from apps.referentiels.edition import ModelPermission
from apps.social.tarifs_views import Services
from apps.validations.serializers import nom_agent
from apps.validations.services import peut_decider

from . import sessions
from .models import ACTIVES, VALIDEES, Inscription, Session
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

    class Meta:
        model = Session
        fields = ["id", "formation", "formation_intitule", "organisme", "organisme_nom",
                  "a_distance", "ville", "pays", "lieu", "a_l_etranger", "date_debut", "date_fin",
                  "heures", "cout", "devise", "taux", "places", "etat", "etat_libelle",
                  "motif_annulation", "inscrits", "valides"]  # fmt: skip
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


class InscriptionSerializer(serializers.ModelSerializer):
    agent_nom = serializers.SerializerMethodField()
    matricule = serializers.CharField(source="agent.matricule")
    unite = serializers.SerializerMethodField()
    statut = serializers.CharField(source="operation.statut")
    statut_libelle = serializers.CharField(source="operation.get_statut_display")
    rejet = serializers.SerializerMethodField()
    retiree = serializers.SerializerMethodField()

    class Meta:
        model = Inscription
        fields = ["id", "agent", "agent_nom", "matricule", "unite", "statut", "statut_libelle",
                  "rejet", "retiree", "motif_retrait"]  # fmt: skip

    def get_agent_nom(self, inscription) -> str:
        return nom_agent(inscription.agent)

    def get_unite(self, inscription) -> str | None:
        """Where the agent worked on the first day."""
        poste = inscription.agent.affectation_au(inscription.session.date_debut)
        return poste.unite.nom if poste else None

    def get_rejet(self, inscription) -> str | None:
        rejets = [d for d in inscription.operation.decisions.all() if d.resultat == "rejetee"]
        return rejets[-1].motif if rejets else None

    def get_retiree(self, inscription) -> bool:
        return inscription.date_retrait is not None


class SessionDetailSerializer(SessionSerializer):
    participants = InscriptionSerializer(source="inscriptions", many=True, read_only=True)
    a_valider = serializers.SerializerMethodField()

    class Meta(SessionSerializer.Meta):
        fields = [*SessionSerializer.Meta.fields, "participants", "a_valider"]

    def get_a_valider(self, session) -> int:
        """How many enrolments wait for the reader."""
        user = self.context["request"].user
        return sum(
            i.operation.statut == "soumise" and peut_decider(i.operation, user)
            for i in session.inscriptions.all()
        )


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
    return Q(*((f"inscriptions__{champ}", valeur) for champ, valeur in condition.children))


INSCRIPTIONS = Inscription.objects.select_related(
    "agent", "session", "operation__auteur"
).prefetch_related("operation__decisions", "agent__affectations__unite")


class SessionViewSet(Services, mixins.ListModelMixin, mixins.RetrieveModelMixin,
                     viewsets.GenericViewSet):  # fmt: skip
    MODULE = "formation"
    permission_classes = [ModelPermission]
    pagination_class = None
    # Counting drops the model's order.
    queryset = (
        Session.objects.select_related("formation", "organisme")
        .order_by(*Session._meta.ordering)
        .annotate(
            inscrits=Count("inscriptions", filter=_depuis_session(ACTIVES)),
            valides=Count("inscriptions", filter=_depuis_session(VALIDEES)),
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


class InscriptionViewSet(Services, viewsets.GenericViewSet):
    MODULE = "formation"
    permission_classes = [ModelPermission]
    queryset = Inscription.objects.select_related("session")

    @action(detail=True, methods=["post"])
    def retirer(self, request, pk=None):
        motif = self.valider(MotifSerializer, request.data)["motif"]
        self.faire(sessions.retirer, self.get_object(), motif, request_author(request))
        return Response(status=status.HTTP_204_NO_CONTENT)
