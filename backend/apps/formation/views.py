"""The catalogue of the trainings and the organisations (training catalogue D5, D6).

GET   /api/formation/catalogue/         all the trainings, those taken out included
POST  /api/formation/catalogue/
PATCH /api/formation/catalogue/<id>/    a correction, or `actif` to take it out and back
GET, POST, PATCH /api/formation/organismes/   the same for the organisations

Whoever opens Formation reads; writing needs the model's own permission. Nothing is deleted.
"""

from rest_framework import mixins, serializers

from apps.core.serializers import BaseModelSerializer
from apps.referentiels.edition import ModelRulesSerializerMixin
from apps.social.views import EcritureSociale

from .models import HEURES_BORNES, Formation, Organisme


def obligatoires(**messages: str) -> dict:
    return {
        champ: {"error_messages": dict.fromkeys(("required", "null", "blank"), message)}
        for champ, message in messages.items()
    }


class FormationSerializer(ModelRulesSerializerMixin, BaseModelSerializer):
    class Meta:
        model = Formation
        fields = ["id", "intitule", "domaine", "objectifs", "competences", "duree_heures",
                  "actif"]  # fmt: skip
        validators = []  # the model's own rules answer
        extra_kwargs = obligatoires(
            intitule="Indiquez l'intitulé.", domaine="Indiquez le domaine."
        ) | {
            "duree_heures": {
                "error_messages": dict.fromkeys(("min_value", "max_value"), HEURES_BORNES)
            }
        }


class OrganismeSerializer(ModelRulesSerializerMixin, BaseModelSerializer):
    type_libelle = serializers.CharField(source="get_type_display", read_only=True)

    class Meta:
        model = Organisme
        fields = ["id", "nom", "type", "type_libelle", "ville", "pays", "contact", "telephone",
                  "courriel", "actif"]  # fmt: skip
        validators = []
        extra_kwargs = obligatoires(
            nom="Indiquez le nom.", type="Choisissez le type.", ville="Indiquez la ville.",
            pays="Indiquez le pays.",
        )  # fmt: skip


class EcritureFormation(EcritureSociale):
    MODULE = "formation"


class FormationViewSet(EcritureFormation, mixins.ListModelMixin):
    serializer_class = FormationSerializer
    queryset = Formation.objects.all()


class OrganismeViewSet(EcritureFormation, mixins.ListModelMixin):
    serializer_class = OrganismeSerializer
    queryset = Organisme.objects.all()
