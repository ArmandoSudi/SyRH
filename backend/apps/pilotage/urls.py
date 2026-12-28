from django.urls import path

from . import views

urlpatterns = [
    path("effectif/", views.EffectifView.as_view()),
    path("absenteisme/", views.AbsenteismeView.as_view()),
    path("masse-salariale/", views.MasseSalarialeView.as_view()),
    path("depenses-medicales/", views.DepensesMedicalesView.as_view()),
]
