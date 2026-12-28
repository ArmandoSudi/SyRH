"""GET /api/sauvegarde/: the state of the backups, for the Administrateur système (backups D7)."""

from rest_framework.response import Response
from rest_framework.views import APIView

from . import sauvegarde
from .messagerie_views import SystemePermission


class SauvegardeView(APIView):
    permission_classes = [SystemePermission]

    def get(self, request):
        etat = sauvegarde.lire_etat() if sauvegarde.configuree() else {}
        return Response({
            "sauvegarde": etat.get("reussie"),
            "essai": etat.get("essai"),
            "problemes": sauvegarde.problemes(),
        })  # fmt: skip
