from django.conf import settings
from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers


class UserSerializer(serializers.ModelSerializer):
    groups = serializers.SerializerMethodField()
    permissions = serializers.SerializerMethodField()
    agent = serializers.SerializerMethodField()
    recoit_alertes = serializers.SerializerMethodField()
    inactivite = serializers.SerializerMethodField()

    class Meta:
        model = get_user_model()
        fields = ["id", "username", "first_name", "last_name", "email", "groups", "permissions",
                  "agent", "recoit_alertes", "resume_quotidien", "inactivite"]  # fmt: skip
        read_only_fields = fields

    def get_agent(self, user) -> dict | None:
        """The agent this account stands for, which places it in the validation circuit
        (validation workflow D2, D19)."""
        agent = user.agent
        if agent is None:
            return None
        noms = " ".join(part for part in (agent.nom, agent.postnom, agent.prenom) if part)
        return {"id": agent.pk, "matricule": agent.matricule, "nom": noms}

    def get_recoit_alertes(self, user) -> bool:
        """Whether the user is in a recipient group of an alert type: the « Alertes » menu
        entry shows for them (alert engine D18)."""
        from apps.alertes.acces import recoit_alertes

        return recoit_alertes(user)

    def get_inactivite(self, user) -> int:
        """The minutes without a gesture before the page signs out (hardening D8)."""
        return settings.SYRH_INACTIVITE

    def get_groups(self, user) -> list[str]:
        return sorted(user.groups.values_list("name", flat=True))

    def get_permissions(self, user) -> list[str]:
        # The frontend mirrors these to shape the menu; the API still checks.
        return sorted(user.get_all_permissions())


class PreferencesSerializer(serializers.ModelSerializer):
    """What a user changes for themself on « Mes préférences » (notifications D10)."""

    class Meta:
        model = get_user_model()
        fields = ["resume_quotidien"]


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(trim_whitespace=False)


class CodeSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=20)

    def validate_code(self, value):
        """The applications show it in two groups."""
        return value.replace(" ", "")


class PasswordChangeSerializer(serializers.Serializer):
    old_password = serializers.CharField(trim_whitespace=False)
    new_password = serializers.CharField(trim_whitespace=False)

    def validate_old_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("Le mot de passe actuel est incorrect.")
        return value

    def validate_new_password(self, value):
        try:
            password_validation.validate_password(value, self.context["request"].user)
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.messages) from error
        return value
