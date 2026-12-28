"""GET /api/pilotage/effectif/, absenteisme/, masse-salariale/, depenses-medicales/: a block of the
dashboard each, with the right of its module (dashboard D1)."""

from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.roles import module_permission

from . import chiffres


class BlocPermission(BasePermission):
    message = "Vous ne pouvez pas consulter ces chiffres."

    def has_permission(self, request, view):
        return request.user.has_perm(view.droit)


class BlocView(APIView):
    permission_classes = [BlocPermission]
    droit: str

    def lire(self) -> dict:
        raise NotImplementedError

    def get(self, request):
        return Response(self.lire())


class EffectifView(BlocView):
    droit = module_permission("agents")
    lire = staticmethod(chiffres.effectif)


class AbsenteismeView(BlocView):
    droit = module_permission("personnel")
    lire = staticmethod(chiffres.absenteisme)


class MasseSalarialeView(BlocView):
    droit = "paie.view_calcul"
    lire = staticmethod(chiffres.masse_salariale)


class DepensesMedicalesView(BlocView):
    droit = module_permission("social")
    lire = staticmethod(chiffres.depenses_medicales)
