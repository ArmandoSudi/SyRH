"""The providers and their agreements (hospitals and providers D12, D15).

GET   /api/social/prestataires/        all of them, by name, with their agreements
POST  /api/social/prestataires/        a provider, with its first agreement in `convention`
GET   /api/social/prestataires/<id>/   one of them
PATCH /api/social/prestataires/<id>/   a correction
POST  /api/social/conventions/         another agreement
PATCH /api/social/conventions/<id>/    a correction, or an earlier end

Whoever opens Social reads; writing needs the model's own permission. Nothing is deleted.
"""

from rest_framework import mixins, viewsets
from rest_framework.response import Response

from apps.core.mixins import AuthorMixin
from apps.referentiels.edition import ModelPermission

from .models import Convention, Prestataire
from .serializers import ConventionSerializer, PrestataireSerializer


class EcritureSociale(AuthorMixin, mixins.CreateModelMixin, viewsets.GenericViewSet):
    """Creation and correction, without PUT nor DELETE: they answer 405."""

    MODULE = "social"
    permission_classes = [ModelPermission]
    pagination_class = None

    def partial_update(self, request, *args, **kwargs):
        serializer = self.get_serializer(self.get_object(), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return Response(serializer.data)


class PrestataireViewSet(EcritureSociale, mixins.ListModelMixin, mixins.RetrieveModelMixin):
    serializer_class = PrestataireSerializer
    queryset = Prestataire.objects.prefetch_related("conventions")


class ConventionViewSet(EcritureSociale):
    serializer_class = ConventionSerializer
    queryset = Convention.objects.all()
