from django.utils import timezone
from rest_framework import serializers

from apps.core.models import BASE_FIELDS
from apps.core.serializers import BaseModelSerializer
from apps.referentiels.edition import ModelRulesSerializerMixin

from .baremes import version_au
from .models import Bareme, MontantGrade, RubriquePaie, TrancheIPR


class MontantGradeSerializer(serializers.ModelSerializer):
    grade_code = serializers.CharField(source="grade.code", read_only=True)
    grade_nom = serializers.CharField(source="grade.nom", read_only=True)

    class Meta:
        model = MontantGrade
        fields = ["grade", "grade_code", "grade_nom", "montant"]


class TrancheIPRSerializer(serializers.ModelSerializer):
    class Meta:
        model = TrancheIPR
        fields = ["plafond", "taux"]


class BaremeSerializer(BaseModelSerializer):
    """A scale version with its lines (pay scales D10); the values its kind does not use are
    null or empty."""

    rubrique_code = serializers.CharField(source="rubrique.code", read_only=True)
    montants = MontantGradeSerializer(many=True, read_only=True)
    tranches = TrancheIPRSerializer(many=True, read_only=True)

    class Meta:
        model = Bareme
        fields = [
            "id", "rubrique", "rubrique_code", "date_effet", "taux", "montant_enfant",
            "montant_epouse", "montants", "tranches", *BASE_FIELDS,
        ]  # fmt: skip


class RubriquePaieSerializer(ModelRulesSerializerMixin, BaseModelSerializer):
    """A pay item (pay items D10); role and base are "" when the mode needs none. It tells the
    kind of scale it takes and its version in force today (pay scales D2, D10)."""

    genre_bareme = serializers.CharField(read_only=True)
    bareme_en_vigueur = serializers.SerializerMethodField()

    class Meta:
        model = RubriquePaie
        fields = [
            "id", "code", "libelle", "libelle_en", "nature", "mode_calcul", "role", "base",
            "imposable", "cotisable", "ordre", "date_ouverture", "date_fermeture",
            "genre_bareme", "bareme_en_vigueur", *BASE_FIELDS,
        ]  # fmt: skip

    def get_bareme_en_vigueur(self, rubrique):
        if not rubrique.pk or not rubrique.genre_bareme:
            return None
        version = version_au(rubrique, timezone.localdate())
        return BaremeSerializer(version).data if version else None
