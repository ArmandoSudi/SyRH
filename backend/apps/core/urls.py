from django.urls import path

from . import messagerie_views, views

urlpatterns = [
    path("health/", views.health, name="health"),
    path("messagerie/", messagerie_views.MessagerieView.as_view(), name="messagerie"),
    path("messagerie/essai/", messagerie_views.EssaiView.as_view(), name="messagerie-essai"),
]
