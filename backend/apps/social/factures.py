"""Writing the providers' invoices (specs/2026-12-28-invoice-entry). Every write goes through here,
under a lock on the invoice, and only while it is being entered (D7)."""

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import connection, models, transaction
from django.db.models import Count, DecimalField, Max, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.referentiels.models import Cle, Parametre, ParametreManquant
from apps.validations import services
from apps.validations.models import FACTURES_SOINS, Operation, TypeOperation

from . import controle, factures_fichier
from .models import (
    ANNULATION_MOTIF,
    DECISION_BORNES,
    DECISION_INCOMPLETE,
    FACTURE_FIGEE,
    FACTURE_PRESTATAIRE,
    LIGNE_FIGEE,
    Devise,
    EtatFacture,
    FactureSoins,
    LigneFacture,
)

VERROU = 0x53795248_0708  # pg_advisory_xact_lock key: "SyRH" + 7.8
AUCUNE_LIGNE = "Cette facture n'a aucune ligne : elle ne peut pas être soumise."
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
    ligne.admis, ligne.motif_admis = None, ""  # decided on another line (dispute statement D1)
    return _enregistrer(ligne, auteur)


@transaction.atomic
def decider_ligne(ligne: LigneFacture, admis: Decimal | None, motif: str, auteur) -> LigneFacture:
    """The amount Social admits, whatever the control says; None goes back to the control
    (dispute statement D1)."""
    ligne = _ligne_a_changer(ligne)
    motif = (motif or "").strip() if admis is not None else ""
    if admis is not None and not 0 <= admis <= ligne.montant:
        raise ValidationError({"admis": [DECISION_BORNES]})
    if admis is not None and not motif:
        raise ValidationError({"motif": [DECISION_INCOMPLETE]})
    ligne.admis, ligne.motif_admis = admis, motif
    return _enregistrer(ligne, auteur)


@transaction.atomic
def retirer_ligne(ligne: LigneFacture, auteur) -> None:
    ligne = _ligne_a_changer(ligne)
    ligne.retiree, ligne.modifie_par = True, auteur
    ligne.save()


# The circuit (dispute statement D3 to D7).


@transaction.atomic
def soumettre(facture: FactureSoins, auteur) -> FactureSoins:
    """Controls the invoice, keeps what was found, and sends it to the author's superior. One
    submission at a time: two invoices never take the same voucher together."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [VERROU])
    facture = _a_changer(facture.pk)
    fait = controle.controler(facture)
    if not fait.lignes:
        raise ValidationError(AUCUNE_LIGNE)
    for c in fait.lignes:
        c.ligne.retenu = c.admis
        c.ligne.constats = [[code.value, texte] for code, texte in c.anomalies]
    # Kept by the submission, whose own entry the audit log has: past the guard, as an import.
    models.QuerySet(LigneFacture).bulk_update(
        [c.ligne for c in fait.lignes], ["retenu", "constats"], batch_size=1000
    )
    facture.a_payer = fait.a_payer
    try:  # agent share D8
        facture.quote_part = Parametre.valeur_au(Cle.QUOTE_PART_SOINS, facture.mois)
    except ParametreManquant:
        facture.quote_part = None
    if facture.operation is None:
        facture.operation = Operation.objects.create(
            type_operation=TypeOperation.FACTURE_SOINS, auteur=auteur, cree_par=auteur,
            modifie_par=auteur,
        )  # fmt: skip
    _enregistrer(facture, auteur)
    services.soumettre(facture.operation, auteur)
    return FactureSoins.objects.get(pk=facture.pk)


def approbation_facture(operation: Operation) -> str:
    """Why the Direction RH must approve an invoice, or "" (D5)."""
    if operation.type_operation not in FACTURES_SOINS:
        return ""
    return raison_approbation(operation.facture_soins, operation.facture_soins.a_payer)


def raison_approbation(facture: FactureSoins, a_payer: Decimal) -> str:
    conteste = facture.total_annonce - a_payer
    raisons = []
    if conteste > 0:
        raisons.append(f"Montant contesté : {controle.nombre(conteste)} {facture.devise}.")
    if facture.devise != Devise.USD:
        raisons.append("Facture en CDF, alors que le seuil d'approbation est en USD.")
    else:
        try:
            seuil = Parametre.valeur_au(Cle.SEUIL_FACTURE, timezone.localdate())
        except ParametreManquant:
            raisons.append("Le seuil d'approbation des factures n'est pas fixé.")
        else:
            if a_payer > seuil:
                raisons.append(f"Montant à payer au-dessus du seuil de {seuil} USD.")
    return " ".join(raisons)


def pour_validations(operations) -> dict[int, dict]:
    """By operation, the invoice « Validations » shows to who may read it (D9)."""
    ids = [op.pk for op in operations if op.type_operation in FACTURES_SOINS]
    if not ids:
        return {}
    lues = avec_totaux(FactureSoins.objects.filter(operation__in=ids)).select_related("prestataire")
    return {
        f.operation_id: {
            "id": f.pk,
            "numero": f.numero,
            "prestataire": f.prestataire.nom,
            "mois": f"{f.mois:%Y-%m}",
            "devise": f.devise,
            "lignes": f.nombre,
            "total_annonce": f"{f.total_annonce:.2f}",
            "a_payer": f"{f.a_payer:.2f}",
            "conteste": f"{f.total_annonce - f.a_payer:.2f}",
        }
        for f in lues
    }
