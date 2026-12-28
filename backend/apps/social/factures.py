"""Writing the providers' invoices (specs/2026-12-28-invoice-entry). Every write goes through here,
under a lock on the invoice, and only while it is being entered (D7)."""

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models import Count, DecimalField, Max, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from . import factures_fichier
from .models import (
    ANNULATION_MOTIF,
    FACTURE_FIGEE,
    FACTURE_PRESTATAIRE,
    LIGNE_FIGEE,
    EtatFacture,
    FactureSoins,
    LigneFacture,
)

ENTETE = ("prestataire", "numero", "mois", "date_facture", "devise", "total_annonce")
LIGNE = ("numero_bon", "patient", "date_soins", "code", "libelle", "quantite", "prix_unitaire",
         "montant")  # fmt: skip


def avec_totaux(queryset):
    """The number of lines and their sum, withdrawn ones left out."""
    en_compte = Q(lignes__retiree=False)
    return queryset.annotate(
        nombre=Count("lignes", filter=en_compte),
        somme=Coalesce(
            Sum("lignes__montant", filter=en_compte),
            Value(Decimal(0)),
            output_field=DecimalField(max_digits=16, decimal_places=2),
        ),
    )


def _a_changer(facture_id: int) -> FactureSoins:
    """The invoice read again under its lock, still being entered."""
    facture = FactureSoins.objects.select_for_update().get(pk=facture_id)
    if not facture.en_saisie:
        raise ValidationError(FACTURE_FIGEE)
    return facture


def _enregistrer(row, auteur):
    row.modifie_par = auteur
    if row._state.adding:
        row.cree_par = auteur
    row.normalise()
    row.full_clean()
    row.save()
    return row


@transaction.atomic
def creer(auteur, contenu: bytes | None = None, fichier_nom: str = "", **entete) -> FactureSoins:
    """A new invoice, with the lines of its file if there is one: both or neither."""
    facture = _enregistrer(FactureSoins(**entete), auteur)
    return importer(facture, contenu, fichier_nom, auteur) if contenu is not None else facture


@transaction.atomic
def corriger(facture: FactureSoins, auteur, **entete) -> FactureSoins:
    facture = _a_changer(facture.pk)
    prestataire = entete.get("prestataire", facture.prestataire)
    if prestataire != facture.prestataire and facture.lignes.filter(retiree=False).exists():
        raise ValidationError({"prestataire": [FACTURE_PRESTATAIRE]})
    for champ, valeur in entete.items():
        setattr(facture, champ, valeur)
    return _enregistrer(facture, auteur)


@transaction.atomic
def annuler(facture: FactureSoins, motif: str, auteur) -> FactureSoins:
    facture = _a_changer(facture.pk)
    if not (motif or "").strip():
        raise ValidationError({"motif": [ANNULATION_MOTIF]})
    facture.etat, facture.motif_annulation = EtatFacture.ANNULEE, motif
    return _enregistrer(facture, auteur)


def _rang(facture: FactureSoins) -> int:
    return facture.lignes.aggregate(rang=Max("rang"))["rang"] or 0


@transaction.atomic
def importer(facture: FactureSoins, contenu: bytes, fichier_nom: str, auteur) -> FactureSoins:
    """The lines of a file, in place of those already there (D6)."""
    lues = factures_fichier.lire(contenu, facture.prestataire)
    facture = _a_changer(facture.pk)
    # One entry in the audit log, the invoice's (D9): neither the lines replaced nor the new ones
    # have their own, so the update goes past the guard of BaseQuerySet on purpose.
    models.QuerySet(LigneFacture).filter(facture=facture, retiree=False).update(
        retiree=True, modifie_par=auteur, date_modification=timezone.now()
    )
    rang = _rang(facture)
    LigneFacture.objects.bulk_create(
        [
            LigneFacture(facture=facture, rang=rang + i, cree_par=auteur, modifie_par=auteur, **lue)
            for i, lue in enumerate(lues, start=1)
        ],
        batch_size=1000,
    )
    facture.fichier_nom, facture.nombre_importe = fichier_nom[:255], len(lues)
    return _enregistrer(facture, auteur)


@transaction.atomic
def ajouter_ligne(facture: FactureSoins, auteur, **valeurs) -> LigneFacture:
    facture = _a_changer(facture.pk)
    return _enregistrer(LigneFacture(facture=facture, rang=_rang(facture) + 1, **valeurs), auteur)


def _ligne_a_changer(ligne: LigneFacture) -> LigneFacture:
    _a_changer(ligne.facture_id)
    ligne = LigneFacture.objects.select_related("facture__prestataire").get(pk=ligne.pk)
    if ligne.retiree:
        raise ValidationError(LIGNE_FIGEE)
    return ligne


@transaction.atomic
def corriger_ligne(ligne: LigneFacture, auteur, **valeurs) -> LigneFacture:
    ligne = _ligne_a_changer(ligne)
    for champ, valeur in valeurs.items():
        setattr(ligne, champ, valeur)
    return _enregistrer(ligne, auteur)


@transaction.atomic
def retirer_ligne(ligne: LigneFacture, auteur) -> None:
    ligne = _ligne_a_changer(ligne)
    ligne.retiree, ligne.modifie_par = True, auteur
    ligne.save()
