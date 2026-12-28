from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone

from .roles import MODULES


class User(AbstractUser):
    """Utilisateur du SIRH.

    Custom model declared from the first migration so that fields can be added
    later without a painful swap.
    """

    # Validation workflow D2: the user's agent gives their unit and function, hence
    # who validates their entries. Set by the Administrateur système.
    agent = models.OneToOneField(
        "agents.Agent",
        verbose_name="agent",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="utilisateur",
        help_text=(
            "L'agent que ce compte représente : son affectation donne son supérieur "
            "hiérarchique dans le circuit de validation."
        ),
    )
    # The second factor (hardening D1, D10): the secret encrypted with the keys of the documents,
    # and the last interval a code was used for.
    double_secret = models.CharField(
        "clé de la double authentification", max_length=255, blank=True, editable=False
    )
    double_depuis = models.DateTimeField(
        "double authentification activée le", null=True, blank=True, editable=False
    )
    double_compteur = models.PositiveBigIntegerField(default=0, editable=False)

    HORS_AUDIT = frozenset({"double_compteur"})

    # Notifications D10: the daily email digest of the new alerts, on unless the user turns
    # it off on « Mes préférences ».
    resume_quotidien = models.BooleanField(
        "recevoir le résumé quotidien par courriel",
        default=True,
        help_text="Un courriel chaque matin avec les nouvelles alertes, s'il y en a.",
    )


class EchecConnexion(models.Model):
    """The failed sign-ins in a row of a user name, known or not (hardening D6)."""

    identifiant = models.CharField("identifiant", max_length=150, unique=True)
    echecs = models.PositiveSmallIntegerField("échecs", default=0)
    dernier = models.DateTimeField("dernier échec", default=timezone.now)
    verrouille_jusqua = models.DateTimeField("verrouillé jusqu'au", null=True)

    class Meta:
        verbose_name = "échec de connexion"
        verbose_name_plural = "échecs de connexion"
        default_permissions = ()

    def __str__(self):
        return self.identifiant


class ModuleAccess(models.Model):
    """Carries one "access" permission per SyRH module; has no table.

    accounts.access_paie opens the Paie module, and so on (see roles.MODULES).
    """

    class Meta:
        managed = False
        default_permissions = ()
        permissions = [
            (f"access_{key}", f"Accès au module {label}") for key, label in MODULES.items()
        ]
        verbose_name = "accès aux modules"

    def __str__(self):
        return self._meta.verbose_name
