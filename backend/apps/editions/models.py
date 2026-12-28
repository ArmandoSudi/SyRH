"""The templates HR edits and the documents issued from them (specs/2026-12-28-document-templates).

Written by apps.editions.services, except the templates, which their API corrects.
"""

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from apps.core.models import NO_DELETE, BaseModel
from apps.registres.models import NonSupprimable

from . import champs

CODE_PRIS = "Ce code est déjà celui d'un autre modèle."
CODE_FORME = "Un code a 2 à 6 lettres ou chiffres, sans espace."
CODE_FIGE = "Des documents portent ce code : il ne change plus."
EDITION_FIGEE = "Un document édité ne change plus : annulez-le et éditez-en un autre."


class Genre(models.TextChoices):
    ATTESTATION = "attestation", "Attestation"
    DECISION = "decision", "Décision"
    COURRIER = "courrier", "Courrier"


class ModeleDocument(NonSupprimable, BaseModel):
    """A template (D1). Its text holds fields such as {{nom_complet}}, checked here (D2)."""

    module = "referentiels"

    code = models.CharField(
        "code", max_length=6, unique=True, error_messages={"unique": CODE_PRIS},
        help_text="Il commence le numéro des documents.",
    )  # fmt: skip
    nom = models.CharField("nom", max_length=120)
    genre = models.CharField("genre", max_length=12, choices=Genre.choices)
    titre = models.CharField("titre", max_length=200, blank=True)
    corps = models.TextField("texte", max_length=10000)
    signataire = models.CharField("signataire", max_length=200)
    actif = models.BooleanField("en usage", default=True)

    class Meta:
        verbose_name = "modèle de document"
        verbose_name_plural = "modèles de documents"
        ordering = ["genre", "nom", "pk"]
        default_permissions = NO_DELETE
        constraints = [
            models.CheckConstraint(
                condition=Q(code__regex=r"^[A-Z0-9]{2,6}$"), name="modeledocument_code",
                violation_error_message=CODE_FORME,
            ),
        ]  # fmt: skip

    def __str__(self):
        return self.nom

    def clean(self):
        super().clean()
        self.code = (self.code or "").strip().upper()
        erreurs = {
            champ: messages
            for champ in ("titre", "corps", "signataire")
            if (messages := champs.verifier(getattr(self, champ) or ""))
        }
        if self.pk:
            ancien = type(self).objects.values_list("code", flat=True).get(pk=self.pk)
            if ancien != self.code and self.documents.exists():
                erreurs["code"] = [CODE_FIGE]
        if erreurs:
            raise ValidationError(erreurs)


class DocumentEdite(NonSupprimable, BaseModel):
    """A document issued for an agent: its text is kept, so it always prints the same (D11)."""

    module = "agents"
    MODIFIABLES = {"motif_annulation"}

    agent = models.ForeignKey(
        "agents.Agent", verbose_name="agent", on_delete=models.PROTECT,
        related_name="documents_edites",
    )  # fmt: skip
    modele = models.ForeignKey(
        ModeleDocument, verbose_name="modèle", on_delete=models.PROTECT, related_name="documents"
    )
    annee = models.PositiveSmallIntegerField("année")
    rang = models.PositiveIntegerField("rang")
    numero = models.CharField("numéro", max_length=20, unique=True)
    jour = models.DateField("date")
    titre = models.CharField("titre", max_length=200, blank=True)
    corps = models.TextField("texte", max_length=10000)
    signataire = models.CharField("signataire", max_length=200)
    motif_annulation = models.CharField("annulé parce que", max_length=255, blank=True)

    class Meta:
        verbose_name = "document édité"
        verbose_name_plural = "documents édités"
        ordering = ["-jour", "-pk"]
        default_permissions = NO_DELETE
        constraints = [
            models.UniqueConstraint(fields=["modele", "annee", "rang"], name="documentedite_rang"),
        ]

    def __str__(self):
        return self.numero

    def save(self, **kwargs):
        if self.pk:
            ancien = type(self).objects.get(pk=self.pk)
            change = {
                f.attname
                for f in self._meta.concrete_fields
                if getattr(self, f.attname) != getattr(ancien, f.attname)
            } - {"date_modification", "modifie_par_id"}
            if change - self.MODIFIABLES or ancien.motif_annulation:
                raise PermissionError(EDITION_FIGEE)
        super().save(**kwargs)
