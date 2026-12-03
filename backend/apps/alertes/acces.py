"""Who reads which alerts (alert engine D18): the users in a type's recipient groups."""

from django.db.models import Q, QuerySet
from rest_framework.permissions import BasePermission

from apps.accounts.roles import ADMIN_GROUP
from apps.referentiels.models import TypeAlerte

NON_DESTINATAIRE = "Vous ne recevez aucune alerte."


def types_recus(user) -> QuerySet[TypeAlerte]:
    """The alert types a user reads: all for a superuser, else those of their groups."""
    if not (user and user.is_authenticated):
        return TypeAlerte.objects.none()
    if user.is_superuser:
        return TypeAlerte.objects.all()
    return TypeAlerte.objects.filter(
        Q(pk__in=TypeAlerte.groupes.through.objects.filter(group__user=user).values("typealerte"))
    )


def recoit_alertes(user) -> bool:
    return types_recus(user).exists()


def est_administrateur(user) -> bool:
    """Reads a failed run's error text (D18)."""
    return user.is_superuser or user.groups.filter(name=ADMIN_GROUP).exists()


class RecoitAlertes(BasePermission):
    message = NON_DESTINATAIRE

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated) and recoit_alertes(request.user)
