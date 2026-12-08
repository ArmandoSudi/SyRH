from django.urls import path

from .views import StagiaireViewSet

DOCUMENT = "<int:pk>/documents/<int:document_pk>/"
STAGE = "<int:pk>/stages/<int:stage_pk>/"


def vue(**actions):
    return StagiaireViewSet.as_view(actions)


urlpatterns = [
    path("", vue(get="list", post="create"), name="stagiaires"),
    path("doublons/", vue(get="doublons"), name="stagiaires-doublons"),
    path("etablissements/", vue(get="etablissements"), name="stagiaires-etablissements"),
    path("primes/", vue(get="primes"), name="stagiaires-primes"),
    path("primes/export/", vue(get="primes_export"), name="stagiaires-primes-export"),
    path("<int:pk>/engagement/", vue(get="engagement"), name="stagiaires-engagement"),
    path("<int:pk>/", vue(get="retrieve", patch="partial_update"), name="stagiaires-detail"),
    path("<int:pk>/stages/", vue(post="ajouter"), name="stagiaires-stages"),
    path(STAGE, vue(patch="corriger"), name="stagiaires-stage"),
    path(f"{STAGE}changements/", vue(post="changement"), name="stagiaires-changements"),
    path(f"{STAGE}changements/<int:changement_pk>/", vue(patch="changement"),
         name="stagiaires-changement"),
    path(f"{STAGE}annulation/", vue(post="annulation"), name="stagiaires-annulation"),
    path(f"{STAGE}attestation/", vue(post="attestation"), name="stagiaires-attestation"),
    path("<int:pk>/documents/", vue(post="deposer"), name="stagiaires-documents"),
    path(f"{DOCUMENT}fichier/", vue(get="fichier"), name="stagiaires-fichier"),
    path(f"{DOCUMENT}retrait/", vue(post="retrait"), name="stagiaires-retrait"),
]  # fmt: skip
