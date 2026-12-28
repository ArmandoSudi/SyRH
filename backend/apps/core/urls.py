from django.urls import path

from . import messagerie_views, sauvegarde_views, views

urlpatterns = [
    path("health/", views.health, name="health"),
    path("sauvegarde/", sauvegarde_views.SauvegardeView.as_view(), name="sauvegarde"),
    path("messagerie/", messagerie_views.MessagerieView.as_view(), name="messagerie"),
    path("messagerie/essai/", messagerie_views.EssaiView.as_view(), name="messagerie-essai"),
]
