"""The lists the users save (specs/2026-12-28-list-builder)."""

from django.db import models

from apps.core.models import NO_DELETE, BaseModel
from apps.registres.models import NonSupprimable


class ListeEnregistree(NonSupprimable, BaseModel):
    """A list saved by its author, `cree_par` (D8). `definition` was checked by moteur.verifier();
    it is checked again when read, the sources may have changed since."""

    module = "agents"

    nom = models.CharField("nom", max_length=120)
    definition = models.JSONField("définition")
    partagee = models.BooleanField("partagée", default=False)
    retiree = models.BooleanField("retirée", default=False)

    class Meta:
        verbose_name = "liste enregistrée"
        verbose_name_plural = "listes enregistrées"
        ordering = ["nom", "pk"]
        default_permissions = NO_DELETE

    def __str__(self):
        return self.nom
