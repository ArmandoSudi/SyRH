"""« Administration › Messagerie », for the Administrateur système (payslips by email D1 to D4,
D14). The password is written, never read back: the answer says only whether one is set."""

from django.db import transaction
from rest_framework import serializers, status
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.roles import module_permission
from apps.validations.serializers import nom_utilisateur

from . import messagerie
from .mixins import request_author
from .models import ParametresMessagerie, Securite


class SystemePermission(BasePermission):
    """The Administrateur système only (D4)."""

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.has_perm(module_permission("systeme")))


class ParametresSerializer(serializers.ModelSerializer):
    mot_de_passe = serializers.CharField(
        write_only=True, required=False, allow_blank=True, trim_whitespace=False, max_length=255
    )
    effacer_mot_de_passe = serializers.BooleanField(write_only=True, required=False)

    class Meta:
        model = ParametresMessagerie
        fields = (
            "hote",
            "port",
            "securite",
            "utilisateur",
            "expediteur_adresse",
            "expediteur_nom",
            "mot_de_passe",
            "effacer_mot_de_passe",
        )
        extra_kwargs = {"port": {"min_value": 1, "max_value": 65535}}

    def validate_hote(self, value):
        value = value.strip()
        if not value or any(c.isspace() for c in value):
            raise serializers.ValidationError("Saisissez le nom ou l'adresse du serveur.")
        return value


class EssaiSerializer(ParametresSerializer):
    adresse = serializers.EmailField()

    class Meta(ParametresSerializer.Meta):
        fields = (*ParametresSerializer.Meta.fields, "adresse")


def decrire(request) -> dict:
    p = messagerie.parametres()
    source = messagerie.source()
    return {
        "parametres": None
        if p is None
        else {
            "hote": p.hote,
            "port": p.port,
            "securite": p.securite,
            "utilisateur": p.utilisateur,
            "expediteur_adresse": p.expediteur_adresse,
            "expediteur_nom": p.expediteur_nom,
            "mot_de_passe_defini": bool(p.mot_de_passe_chiffre),
            "modifie_le": p.date_modification,
            "modifie_par": nom_utilisateur(p.modifie_par),
        },
        "source": source,
        "source_libelle": messagerie.SOURCES[source],
        "securites": [{"valeur": v, "libelle": t} for v, t in Securite.choices],
        "adresse_essai": request.user.email,
    }


class MessagerieView(APIView):
    permission_classes = [SystemePermission]

    def get(self, request):
        return Response(decrire(request))

    def put(self, request):
        serializer = ParametresSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        valeurs = dict(serializer.validated_data)
        mot_de_passe = valeurs.pop("mot_de_passe", "")
        effacer = valeurs.pop("effacer_mot_de_passe", False)
        auteur = request_author(request)
        with transaction.atomic():
            p = ParametresMessagerie.objects.select_for_update().filter(pk=1).first()
            if p is None:
                p = ParametresMessagerie(pk=1, cree_par=auteur)
            for champ, valeur in valeurs.items():
                setattr(p, champ, valeur)
            # An empty password keeps the saved one (D2).
            if effacer:
                p.mot_de_passe_chiffre = ""
            elif mot_de_passe:
                p.mot_de_passe_chiffre = messagerie.chiffrer(mot_de_passe)
            p.modifie_par = auteur
            p.save()
        return Response(decrire(request))

    def delete(self, request):
        """Back to the environment's settings (D1)."""
        p = messagerie.parametres()
        if p is not None:
            p.delete(auteur=request_author(request))
        return Response(decrire(request))


class EssaiView(APIView):
    """A test email with the settings on the screen, saved or not (D3)."""

    permission_classes = [SystemePermission]

    def post(self, request):
        serializer = EssaiSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        v = serializer.validated_data
        adresse = v["adresse"]
        mot_de_passe = v.get("mot_de_passe", "")
        if not mot_de_passe and not v.get("effacer_mot_de_passe"):
            p = messagerie.parametres()
            try:
                mot_de_passe = messagerie.dechiffrer(p.mot_de_passe_chiffre) if p else ""
            except messagerie.MotDePasseIndechiffrable as error:
                return Response({"envoye": False, "message": str(error)})
        reglages = messagerie.Reglages(
            hote=v["hote"],
            port=v.get("port", 587),
            securite=v.get("securite", Securite.STARTTLS),
            utilisateur=v.get("utilisateur", ""),
            mot_de_passe=mot_de_passe,
            expediteur_adresse=v["expediteur_adresse"],
            expediteur_nom=v.get("expediteur_nom", ""),
        )
        envoye, message = messagerie.essayer(reglages, adresse)
        return Response({"envoye": envoye, "message": message}, status=status.HTTP_200_OK)
