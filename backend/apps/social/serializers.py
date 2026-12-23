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
    only the agreement's own rules are checked."""

    class Meta:
        model = Convention
        fields = ["numero", "date_debut", "date_fin"]

    def validate(self, attrs):
        try:
            Convention(**attrs).full_clean(exclude=["prestataire"])
        except DjangoValidationError as error:
            raise serializers.ValidationError(as_drf_errors(error)) from error
        return attrs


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
        convention = attrs.pop("convention", None)
        attrs = super().validate(attrs)
        if convention and self.instance is None:
            attrs["convention"] = convention
        return attrs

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
