from django.utils import timezone
from rest_framework import serializers

from . import registre
from .models import Alerte, EtatAlerte, ExecutionAlertes

ETATS = (*EtatAlerte.values, "fermees")
ETAT_INCONNU = "État inconnu. Valeurs possibles : " + ", ".join(ETATS) + "."


class FiltreSerializer(serializers.Serializer):
    """?type= (an alert type id) and ?etat= (ouverte by default, echue, resolue, or fermees
    for both closed states) of the alerts list (D17)."""

    type = serializers.IntegerField(required=False)
    etat = serializers.ChoiceField(
        choices=ETATS, default=EtatAlerte.OUVERTE, error_messages={"invalid_choice": ETAT_INCONNU}
    )


class AlerteSerializer(serializers.ModelSerializer):
    type_nom = serializers.CharField(source="type.nom", read_only=True)
    type_code = serializers.CharField(source="type.code", read_only=True)
    etat_libelle = serializers.CharField(source="get_etat_display", read_only=True)
    agent = serializers.SerializerMethodField()
    stagiaire = serializers.SerializerMethodField()
    objet_libelle = serializers.SerializerMethodField()
    jours_restants = serializers.SerializerMethodField()
    nouvelle = serializers.SerializerMethodField()

    class Meta:
        model = Alerte
        fields = ["id", "type", "type_nom", "type_code", "agent", "stagiaire", "objet_libelle",
                  "echeance", "jours_restants", "delai_jours", "etat", "etat_libelle", "ouverte_le",
                  "fermee_le", "nouvelle"]  # fmt: skip
        read_only_fields = fields

    def get_agent(self, alerte) -> dict | None:
        agent = alerte.agent
        if agent is None:
            return None
        noms = " ".join(part for part in (agent.nom, agent.postnom, agent.prenom) if part)
        return {"id": agent.pk, "matricule": agent.matricule, "nom": noms}

    def get_stagiaire(self, alerte) -> dict | None:
        stagiaire = alerte.stagiaire
        return stagiaire and {"id": stagiaire.pk, "nom": str(stagiaire)}

    def get_objet_libelle(self, alerte) -> str:
        return registre.libelle(alerte.type.code, alerte.objet, alerte.echeance)

    def get_nouvelle(self, alerte) -> bool:
        """Not seen yet by the user (notifications D1), from the view's `vue` annotation."""
        return not getattr(alerte, "vue", True)

    def get_jours_restants(self, alerte) -> int:
        return (alerte.echeance - timezone.localdate()).days


class ExecutionSerializer(serializers.ModelSerializer):
    etat_libelle = serializers.CharField(source="get_etat_display", read_only=True)
    totaux = serializers.DictField(read_only=True)
    erreur = serializers.SerializerMethodField()

    class Meta:
        model = ExecutionAlertes
        fields = ["id", "jour", "debut", "fin", "etat", "etat_libelle", "totaux", "bilan",
                  "avertissements", "erreur"]  # fmt: skip
        read_only_fields = fields

    def get_erreur(self, execution) -> str | None:
        """The error text for administrators only (D18)."""
        return execution.erreur if self.context.get("administrateur") else None


class TypeRecuSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    code = serializers.CharField()
    nom = serializers.CharField()
