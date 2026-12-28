"""Writing and reading the price lists (tariff grid, specs/2026-12-23-tariff-grid).

grille_au() and prix_au() say what an act costs on a day; LecteurDePrix does so for a whole invoice.
Nothing else reads a price (D17). The versions are written here only, under a lock on their provider, so that two
versions in use never share a date.
"""

import hashlib
import json
from collections.abc import Iterable
from datetime import date

from django.core.exceptions import ValidationError
from django.db import transaction

from . import tarifs_fichier
from .models import (
    GRILLE_EXISTE,
    GRILLE_FIGEE,
    EtatGrille,
    GrilleTarifaire,
    OrigineGrille,
    Prestataire,
    Tarif,
)
from .tarifs_ecarts import comparer

RIEN_A_COPIER = "Ce prestataire n'a aucune version avant cette date."
APERCU_PERIME = (
    "La grille ou le fichier a changé depuis l'aperçu : relisez les changements avant "
    "d'enregistrer."
)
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


class LecteurDePrix:
    """prix_au() for many acts of one provider, read at once (invoice control D12)."""

    def __init__(self, prestataire, codes: Iterable[str]):
        self.versions = list(
            GrilleTarifaire.objects.filter(
                prestataire=prestataire, etat=EtatGrille.EN_USAGE
            ).order_by("-date_effet")
        )
        self.tarifs = {
            (t.grille_id, t.code): t
            for t in Tarif.objects.filter(
                grille__in=self.versions, code__in=set(codes), retire=False
            )
        }

    def grille(self, jour: date) -> GrilleTarifaire | None:
        return next((g for g in self.versions if g.date_effet <= jour), None)

    def prix(self, code: str, jour: date) -> Tarif | None:
        grille = self.grille(jour)
        return self.tarifs.get((grille.pk, code)) if grille else None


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


def actes(grille: GrilleTarifaire | None):
    return grille.tarifs.filter(retire=False).values(*CHAMPS) if grille else []


def comparaison(grille: GrilleTarifaire) -> dict:
    """With the version in use before it (D16)."""
    avant = version_avant(grille.prestataire_id, grille.date_effet)
    return _comparaison(avant, actes(grille))


def _comparaison(avant: GrilleTarifaire | None, apres: Iterable[dict]) -> dict:
    return {"reference": avant and avant.date_effet, **comparer(actes(avant), apres)}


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
    return creer(prestataire, date_effet, OrigineGrille.COPIE, auteur, actes(source))


def _apercu(prestataire: Prestataire, date_effet: date, lignes: list[dict]) -> dict:
    remplacee = en_usage_le(prestataire, date_effet)
    avant = version_avant(prestataire, date_effet)
    vu = {
        "nombre": len(lignes),
        "remplace": remplacee is not None,
        **_comparaison(avant, lignes),
    }
    # What was shown is what is saved: the file, and the versions it stands against (D14).
    cle = [vu, lignes, remplacee and [remplacee.pk, list(actes(remplacee))]]
    empreinte = hashlib.sha256(json.dumps(cle, default=str).encode()).hexdigest()
    return {**vu, "empreinte": empreinte}


def apercu(prestataire: Prestataire, date_effet: date, contenu: bytes) -> dict:
    """What a file would change. Saves nothing."""
    return _apercu(prestataire, date_effet, tarifs_fichier.lire(contenu, prestataire))


@transaction.atomic
def importer(
    prestataire: Prestataire, date_effet: date, contenu: bytes, empreinte: str, auteur,
    *, fichier_nom: str, remplacer: bool = False,
) -> GrilleTarifaire:  # fmt: skip
    lignes = tarifs_fichier.lire(contenu, prestataire)
    verrouiller(prestataire.pk)
    if _apercu(prestataire, date_effet, lignes)["empreinte"] != empreinte:
        raise ValidationError(APERCU_PERIME)
    return creer(
        prestataire, date_effet, OrigineGrille.IMPORT, auteur, lignes,
        fichier_nom=fichier_nom[:255], remplacer=remplacer,
    )  # fmt: skip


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
