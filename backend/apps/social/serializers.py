from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers

from apps.core.models import BASE_FIELDS
from apps.core.serializers import BaseModelSerializer
from apps.referentiels.edition import ModelRulesSerializerMixin, as_drf_errors

from .models import Convention, Prestataire


class ConventionSerializer(ModelRulesSerializerMixin, BaseModelSerializer):
    """An agreement with its state today (D11)."""

    etat = serializers.SerializerMethodField()
    etat_libelle = serializers.SerializerMethodField()

    class Meta:
        model = Convention
        fields = ["id", "prestataire", "numero", "date_debut", "date_fin", "etat", "etat_libelle",
                  *BASE_FIELDS]  # fmt: skip

    def get_etat(self, obj) -> str:
        return obj.etat().value

    def get_etat_libelle(self, obj) -> str:
        return obj.etat().label


class PremiereConventionSerializer(serializers.ModelSerializer):
    """The first agreement, typed with its provider (D19): the provider does not exist yet, so
    only the agreement's own rules are checked, by PrestataireSerializer."""

    class Meta:
        model = Convention
        fields = ["numero", "date_debut", "date_fin"]


class PrestataireSerializer(ModelRulesSerializerMixin, BaseModelSerializer):
    """A provider with its agreements, newest first (D15). `convention` is read on creation only:
    afterwards an agreement has its own address."""

    type_libelle = serializers.CharField(source="get_type_display", read_only=True)
    etat = serializers.SerializerMethodField()
    etat_libelle = serializers.SerializerMethodField()
    conventions = ConventionSerializer(many=True, read_only=True)
    convention = PremiereConventionSerializer(write_only=True, required=False, allow_null=True)

    class Meta:
        model = Prestataire
        fields = ["id", "type", "type_libelle", "code", "nom", "adresse", "ville", "contact",
                  "telephone", "courriel", "etat", "etat_libelle", "conventions", "convention",
                  *BASE_FIELDS]  # fmt: skip

    def get_etat(self, obj) -> str:
        return obj.etat().value

    def get_etat_libelle(self, obj) -> str:
        return obj.etat().label

    def validate(self, attrs):
        """The provider's errors and those of its agreement, together."""
        convention = attrs.pop("convention", None)
        if not convention or self.instance is not None:
            return super().validate(attrs)
        erreurs = {}
        try:
            attrs = super().validate(attrs)
        except serializers.ValidationError as error:
            erreurs = dict(error.detail)
        try:
            Convention(**convention).full_clean(exclude=["prestataire"])
        except DjangoValidationError as error:
            erreurs["convention"] = as_drf_errors(error)
        if erreurs:
            raise serializers.ValidationError(erreurs)
        return {**attrs, "convention": convention}

    def create(self, validated_data):
        convention = validated_data.pop("convention", None)
        with transaction.atomic():
            prestataire = super().create(validated_data)
            if convention:
                auteur = prestataire.cree_par
                Convention.objects.create(
                    prestataire=prestataire, cree_par=auteur, modifie_par=auteur, **convention
                )
        return prestataire
