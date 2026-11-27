from django.urls import path
from rest_framework.routers import SimpleRouter

from .dependant_views import ConjointViewSet, EnfantViewSet
from .document_views import DocumentViewSet
from .evenement_views import EvenementViewSet
from .views import AgentViewSet

router = SimpleRouter()
router.register("", AgentViewSet, basename="agents-agent")

documents = DocumentViewSet.as_view({"get": "list", "post": "create"})
fichier = DocumentViewSet.as_view({"get": "fichier"})
retrait = DocumentViewSet.as_view({"post": "retrait"})
evenements = EvenementViewSet.as_view({"get": "list"})
joindre = EvenementViewSet.as_view({"post": "joindre"})
detacher = EvenementViewSet.as_view({"post": "retrait"})
conjoint = ConjointViewSet.as_view({"post": "create"})
conjoint_detail = ConjointViewSet.as_view({"patch": "partial_update"})
enfants = EnfantViewSet.as_view({"post": "create"})
enfant_detail = EnfantViewSet.as_view({"patch": "partial_update"})
EVENEMENT = "<int:agent_pk>/evenements/<str:modele>/<int:objet_id>/pieces/"

urlpatterns = [
    path("<int:agent_pk>/documents/", documents, name="agents-documents"),
    path("<int:agent_pk>/documents/<int:pk>/fichier/", fichier, name="agents-document-fichier"),
    path("<int:agent_pk>/documents/<int:pk>/retrait/", retrait, name="agents-document-retrait"),
    path("<int:agent_pk>/evenements/", evenements, name="agents-evenements"),
    path("<int:agent_pk>/conjoint/", conjoint, name="agents-conjoint"),
    path("<int:agent_pk>/conjoint/<int:pk>/", conjoint_detail, name="agents-conjoint-detail"),
    path("<int:agent_pk>/enfants/", enfants, name="agents-enfants"),
    path("<int:agent_pk>/enfants/<int:pk>/", enfant_detail, name="agents-enfant-detail"),
    path(EVENEMENT, joindre, name="agents-evenement-joindre"),
    path(f"{EVENEMENT}<int:lien>/retrait/", detacher, name="agents-evenement-retrait"),
    *router.urls,
]
