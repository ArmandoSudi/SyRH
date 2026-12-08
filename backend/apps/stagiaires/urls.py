from django.urls import path

from .views import StagiaireViewSet

STAGE = "<int:pk>/stages/<int:stage_pk>/"


def vue(**actions):
    return StagiaireViewSet.as_view(actions)


urlpatterns = [
    path("", vue(get="list", post="create"), name="stagiaires"),
    path("doublons/", vue(get="doublons"), name="stagiaires-doublons"),
    path("etablissements/", vue(get="etablissements"), name="stagiaires-etablissements"),
    path("<int:pk>/", vue(get="retrieve", patch="partial_update"), name="stagiaires-detail"),
    path("<int:pk>/stages/", vue(post="ajouter"), name="stagiaires-stages"),
    path(STAGE, vue(patch="corriger"), name="stagiaires-stage"),
    path(f"{STAGE}changements/", vue(post="changement"), name="stagiaires-changements"),
    path(f"{STAGE}changements/<int:changement_pk>/", vue(patch="changement"),
         name="stagiaires-changement"),
    path(f"{STAGE}annulation/", vue(post="annulation"), name="stagiaires-annulation"),
]  # fmt: skip
