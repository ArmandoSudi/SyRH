"""What is missing before SyRH goes live (production D5)."""

from collections.abc import Iterator

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.checks import run_checks

from . import messagerie, sauvegarde


def manques() -> list[str]:
    return [*_reglages(), *_comptes(), *(f"Sauvegardes : {dit}" for dit in sauvegarde.problemes())]


def _reglages() -> Iterator[str]:
    if settings.DEBUG:
        yield "DJANGO_DEBUG est activé."
    if settings.SYRH_ENVIRONNEMENT != "production":
        yield f"SYRH_ENVIRONNEMENT vaut « {settings.SYRH_ENVIRONNEMENT} »."
    if not settings.SECURE_COOKIES:
        yield "DJANGO_SECURE_COOKIES est désactivé : les cookies passent sans HTTPS."
    if not settings.SYRH_URL.startswith("https://"):
        yield f"SYRH_URL n'est pas une adresse https : {settings.SYRH_URL}."
    if not settings.SYRH_DOUBLE_AUTHENTIFICATION:
        yield "La double authentification est désactivée."
    if messagerie.source() == "console":
        yield "Aucun serveur de messagerie : les courriels ne partent pas."
    for probleme in run_checks(include_deployment_checks=True):
        if not probleme.is_silenced():
            yield f"Django : {probleme.msg}"


def _comptes() -> Iterator[str]:
    actifs = get_user_model().objects.filter(is_active=True)
    demo = actifs.filter(username__startswith="demo.").count()
    if demo:
        yield f"{demo} compte(s) de démonstration actif(s)."
    administrateurs = actifs.filter(groups__name="Administrateur système")
    if administrateurs.count() < 2:
        yield "Moins de deux administrateurs du système : un seul téléphone perdu bloque tout."
    if administrateurs.filter(double_depuis=None).exists():
        yield "Un administrateur du système ne s'est pas encore connecté avec son téléphone."
    if administrateurs.filter(email="").exists():
        yield "Un administrateur du système n'a pas d'adresse électronique."
