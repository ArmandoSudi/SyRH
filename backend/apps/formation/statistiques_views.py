"""The statistics of a year (training statistics).

GET /api/formation/statistiques/?annee=2026
GET /api/formation/statistiques/excel/?annee=2026
"""

from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasModuleAccess
from apps.social.tarifs_views import Services, classeur

from . import statistiques
from .plans_views import AnneeSerializer


def rang_json(rang: statistiques.Rang) -> dict:
    return {
        "cle": rang.cle,
        "nom": rang.nom,
        "effectif": len(rang.effectif),
        "part": rang.part,
        "agents": len(rang.agents),
        "participations": rang.participations,
        "heures": rang.heures,
        "cout": f"{rang.cout:.2f}",
    }


class StatistiquesView(Services, APIView):
    permission_classes = [HasModuleAccess("formation")]

    def lire(self, request) -> statistiques.Statistiques:
        annee = self.valider(AnneeSerializer, request.query_params)["annee"]
        return statistiques.statistiques(annee)

    def get(self, request):
        lues = self.lire(request)
        return Response({
            "annee": lues.annee,
            "jour": lues.jour,
            "total": rang_json(lues.total),
            "lectures": {
                nom: [rang_json(r) for r in rangs] for nom, rangs in lues.lectures.items()
            },
            "a_saisir": lues.a_saisir,
            "sans_cout": lues.sans_cout,
            "sans_participant": f"{lues.sans_participant:.2f}",
        })  # fmt: skip


class StatistiquesExcelView(StatistiquesView):
    def get(self, request):
        lues = self.lire(request)
        return classeur(f"formation-{lues.annee}.xlsx", statistiques.classeur(lues))
