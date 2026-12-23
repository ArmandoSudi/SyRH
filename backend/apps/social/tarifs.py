"""Writing and reading the price lists (tariff grid, specs/2026-12-23-tariff-grid).

grille_au() and prix_au() are the only two that say what an act costs on a day: the invoice control
reads them (D17). The versions are written here only, under a lock on their provider, so that two
versions in use never share a date.
"""

from collections.abc import Iterable
from datetime import date

from django.core.exceptions import ValidationError
from django.db import transaction

from .models import (
    GRILLE_EXISTE,
    GRILLE_FIGEE,
    EtatGrille,
    GrilleTarifaire,
    OrigineGrille,
    Prestataire,
    Tarif,
)

RIEN_A_COPIER = "Ce prestataire n'a aucune version avant cette date."
CHAMPS = ("code", "libelle", "categorie", "prix", "devise")


def grille_au(prestataire, jour: date) -> GrilleTarifaire | None:
    """The version in force on a day."""
    return (
        GrilleTarifaire.objects.filter(
            prestataire=prestataire, etat=EtatGrille.EN_USAGE, date_effet__lte=jour
        )
        .order_by("-date_effet")
        .first()
    )


def prix_au(prestataire, code: str, jour: date) -> Tarif | None:
    """The act as priced on a day, or None: no version yet, or not in it."""
    grille = grille_au(prestataire, jour)
    if grille is None:
        return None
    return grille.tarifs.filter(code=" ".join(code.split()).upper(), retire=False).first()


def version_avant(prestataire, jour: date) -> GrilleTarifaire | None:
    """The last version in use that starts before a day: what one starting then replaces."""
    return (
        GrilleTarifaire.objects.filter(
            prestataire=prestataire, etat=EtatGrille.EN_USAGE, date_effet__lt=jour
        )
        .order_by("-date_effet")
        .first()
    )


def en_usage_le(prestataire, jour: date) -> GrilleTarifaire | None:
    return GrilleTarifaire.objects.filter(
        prestataire=prestataire, etat=EtatGrille.EN_USAGE, date_effet=jour
    ).first()


def verrouiller(prestataire_id: int) -> None:
    Prestataire.objects.select_for_update().get(pk=prestataire_id)


@transaction.atomic
def creer(
    prestataire: Prestataire,
    date_effet: date,
    origine: OrigineGrille,
    auteur,
    lignes: Iterable[dict] = (),
    *,
    fichier_nom: str = "",
    remplacer: bool = False,
) -> GrilleTarifaire:
    """A version with all its acts (`lignes`, already checked). `remplacer` sets aside the one of
    the same date (D2)."""
    verrouiller(prestataire.pk)
    ancienne = en_usage_le(prestataire, date_effet)
    if ancienne is not None:
        if not remplacer:
            raise ValidationError({"date_effet": [GRILLE_EXISTE]})
        ecarter(ancienne, EtatGrille.REMPLACEE, auteur)
    lignes = list(lignes)
    grille = GrilleTarifaire(
        prestataire=prestataire, date_effet=date_effet, origine=origine, fichier_nom=fichier_nom,
        nombre_initial=len(lignes), cree_par=auteur, modifie_par=auteur,
    )  # fmt: skip
    grille.full_clean()
    grille.save()
    # One entry in the audit log, the version's: it keeps its acts itself (D19).
    Tarif.objects.bulk_create(
        [Tarif(grille=grille, cree_par=auteur, modifie_par=auteur, **ligne) for ligne in lignes],
        batch_size=1000,
    )
    return grille


@transaction.atomic
def copier(prestataire: Prestataire, date_effet: date, auteur) -> GrilleTarifaire:
    verrouiller(prestataire.pk)
    source = version_avant(prestataire, date_effet)
    if source is None:
        raise ValidationError({"depart": [RIEN_A_COPIER]})
    lignes = source.tarifs.filter(retire=False).values(*CHAMPS)
    return creer(prestataire, date_effet, OrigineGrille.COPIE, auteur, lignes)


def ecarter(grille: GrilleTarifaire, etat: EtatGrille, auteur) -> None:
    grille.etat, grille.modifie_par = etat, auteur
    grille.save()


@transaction.atomic
def annuler(grille: GrilleTarifaire, auteur) -> GrilleTarifaire:
    """The version before goes on (D3)."""
    grille = _a_changer(grille)
    ecarter(grille, EtatGrille.ANNULEE, auteur)
    return grille


@transaction.atomic
def changer_date(grille: GrilleTarifaire, date_effet: date, auteur) -> GrilleTarifaire:
    grille = _a_changer(grille)
    autre = en_usage_le(grille.prestataire_id, date_effet)
    if autre is not None and autre.pk != grille.pk:
        raise ValidationError({"date_effet": [GRILLE_EXISTE]})
    grille.date_effet, grille.modifie_par = date_effet, auteur
    grille.save()
    return grille


def _a_changer(grille: GrilleTarifaire) -> GrilleTarifaire:
    """The version read again under the lock, still in use."""
    verrouiller(grille.prestataire_id)
    grille = GrilleTarifaire.objects.select_related("prestataire").get(pk=grille.pk)
    if not grille.en_usage:
        raise ValidationError(GRILLE_FIGEE)
    return grille
