from apps.core.models import BASE_FIELDS
from apps.core.serializers import BaseModelSerializer
from apps.referentiels.edition import ModelRulesSerializerMixin

from .models import RubriquePaie


class RubriquePaieSerializer(ModelRulesSerializerMixin, BaseModelSerializer):
    """A pay item (pay items D10); role and base are "" when the mode needs none."""

    class Meta:
        model = RubriquePaie
        fields = [
            "id", "code", "libelle", "libelle_en", "nature", "mode_calcul", "role", "base",
            "imposable", "cotisable", "ordre", "date_ouverture", "date_fermeture", *BASE_FIELDS,
        ]  # fmt: skip
