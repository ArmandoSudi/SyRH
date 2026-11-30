"""Importing existing files from the template (data import D12 to D15).

GET  /api/agents/import/modele/       the template, generated from today's reference data
POST /api/agents/import/verifier/     dry run of an uploaded file: counts or errors
POST /api/agents/import/              import it, all or nothing
GET  /api/agents/import/historique/   the past imports

The Direction RH only (agents.importer_dossiers).
"""

from django.http import HttpResponse
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.roles import module_permission

from .importation.import_ import importer
from .importation.lecture import FichierInvalide
from .importation.modele import modele
from .models import ImportDossiers

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
FICHIER_MANQUANT = "Choisissez le fichier à importer."


class ImportPermission(BasePermission):
    message = "L'import des dossiers est réservé à la Direction RH."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user and user.is_authenticated and user.has_perm(module_permission("agents"))
            and user.has_perm("agents.importer_dossiers")
        )  # fmt: skip


class FichierSerializer(serializers.Serializer):
    fichier = serializers.FileField(error_messages={"required": FICHIER_MANQUANT})


class ModeleView(APIView):
    permission_classes = [ImportPermission]

    def get(self, request):
        response = HttpResponse(modele(timezone.localdate()), content_type=XLSX)
        response["Content-Disposition"] = 'attachment; filename="modele-import-dossiers.xlsx"'
        return response


class _ImportBase(APIView):
    permission_classes = [ImportPermission]
    verifier = True

    def post(self, request):
        data = FichierSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        fichier = data.validated_data["fichier"]
        try:
            resultat = importer(fichier.read(), request.user, verifier=self.verifier,
                                nom_fichier=fichier.name)  # fmt: skip
        except FichierInvalide as error:
            return Response({"fichier": [str(error)]}, status=status.HTTP_400_BAD_REQUEST)
        if self.verifier:
            return Response(resultat.as_dict())
        code = status.HTTP_201_CREATED if resultat.enregistre else status.HTTP_400_BAD_REQUEST
        return Response(resultat.as_dict(), status=code)


class VerifierView(_ImportBase):
    verifier = True


class ImporterView(_ImportBase):
    verifier = False


class HistoriqueView(APIView):
    permission_classes = [ImportPermission]

    def get(self, request):
        rows = ImportDossiers.objects.select_related("cree_par")
        return Response([
            {"id": row.pk, "nom_fichier": row.nom_fichier, "date": row.date_creation,
             "auteur": (row.cree_par.get_full_name() or row.cree_par.username)
             if row.cree_par else None, "comptes": row.comptes}
            for row in rows
        ])  # fmt: skip
