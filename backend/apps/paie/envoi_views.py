"""The payslips of a month by email (payslips by email D6, D13, D15): GET the report, POST a
sending of what is left. The report never holds an address."""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.roles import module_permission
from apps.core.mixins import request_author
from apps.referentiels.edition import as_drf_errors

from . import envois
from .models import PeriodePaie


class EnvoiPermission(BasePermission):
    """Read by those who open Paie (Rémunération, its chef, the Direction RH); sent by those with
    the right to (D15)."""

    message = "Vous ne pouvez pas envoyer les bulletins par courriel."

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated and user.has_perm(module_permission("paie"))):
            return False
        return request.method in SAFE_METHODS or user.has_perm("paie.envoyer_bulletins")


def _periode(pk: int) -> PeriodePaie:
    return get_object_or_404(PeriodePaie.objects.prefetch_related("clotures__operation"), pk=pk)


class EnvoisView(APIView):
    permission_classes = [EnvoiPermission]

    def get(self, request, pk):
        return Response(envois.rapport(_periode(pk)))

    def post(self, request, pk):
        try:
            envois.lancer(_periode(pk), request_author(request))
        except DjangoValidationError as error:
            raise serializers.ValidationError(as_drf_errors(error)) from error
        return Response(envois.rapport(_periode(pk)), status=status.HTTP_202_ACCEPTED)
