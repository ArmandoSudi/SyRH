"""The versions of the payslip's header (payslip D16 to D20, specs/2026-12-16-payslip-pdf).

The month paid takes the version in force on its last day; a month before the first version takes
the first one. So that a closed month always prints the same header, the versions it can read are
no longer corrected and none is added before its end.
"""

import io
import warnings
from collections.abc import Iterable
from datetime import date

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction
from django.db.models import Max
from PIL import Image

from apps.agents.jours_paie import fin_du_mois
from apps.agents.releves import du_mois
from apps.referentiels.models import fr
from apps.validations.models import EN_COURS, Operation, StatutOperation, TypeOperation

from .models import EN_TETE_EXISTE, EnTeteBulletin, PeriodePaie

LIGNES_MAX, LIGNE_MAX = 4, 80
LOGO_MAX = 1024 * 1024
COTE_MAX = 4000

VERSION_IMPRIMEE = (
    "La paie {mois} est clôturée : cet en-tête ne se corrige plus, pour que ses bulletins "
    "s'impriment toujours à l'identique. Ajoutez un nouvel en-tête."
)
APRES_CLOTURE = "La paie {mois} est clôturée : un nouvel en-tête prend effet après le {jour}."
DATE_REQUISE = "Indiquez la date d'effet."
ADRESSE_REQUISE = "Indiquez l'adresse."
ADRESSE_LIGNES = f"L'adresse tient en {LIGNES_MAX} lignes au plus."
ADRESSE_LONGUE = f"Une ligne de l'adresse a {LIGNE_MAX} caractères au plus."
LOGO_FORMAT = "Format refusé : le logo est une image PNG ou JPEG."
LOGO_GROS = "Le logo dépasse 1 Mo."
LOGO_GRAND = f"Le logo dépasse {COTE_MAX} pixels de côté."
LOGO_ABIME = "Cette image ne peut pas être lue : le fichier est abîmé."


def dernier_mois_clos() -> date | None:
    """The last closed month that has payslips."""
    return PeriodePaie.objects.filter(
        clotures__remplace=False, clotures__calcul__isnull=False,
        clotures__operation__statut=StatutOperation.VALIDEE,
    ).aggregate(mois=Max("mois"))["mois"]  # fmt: skip


def version_du_mois(mois: date, versions: Iterable[EnTeteBulletin]) -> EnTeteBulletin | None:
    """The header of a month's payslips (D17)."""
    fin = fin_du_mois(mois)
    par_date = sorted(versions, key=lambda v: v.date_effet)
    en_vigueur = [v for v in par_date if v.date_effet <= fin]
    return en_vigueur[-1] if en_vigueur else next(iter(par_date), None)


def limite(versions: Iterable[EnTeteBulletin], clos: date | None) -> date | None:
    """The day a version must follow not to change a closed month, None when nothing is locked
    (D18). The first version, however late, heads the closed months that come before it."""
    premiere = min((v.date_effet for v in versions), default=None)
    if clos is None or premiere is None:
        return None
    return max(fin_du_mois(clos), premiere)


def correction_refusee(
    version: EnTeteBulletin, versions: Iterable[EnTeteBulletin], clos: date | None
) -> str:
    """Why a version is no longer corrected, or ""."""
    jour = limite(versions, clos)
    if jour is None or version.date_effet > jour:
        return ""
    return VERSION_IMPRIMEE.format(mois=du_mois(clos))


def lire_adresse(texte) -> str:
    lignes = [" ".join(ligne.split()) for ligne in str(texte or "").splitlines()]
    lignes = [ligne for ligne in lignes if ligne]
    if not lignes:
        raise ValidationError({"adresse": [ADRESSE_REQUISE]})
    if len(lignes) > LIGNES_MAX:
        raise ValidationError({"adresse": [ADRESSE_LIGNES]})
    if any(len(ligne) > LIGNE_MAX for ligne in lignes):
        raise ValidationError({"adresse": [ADRESSE_LONGUE]})
    return "\n".join(lignes)


def lire_logo(fichier) -> bytes:
    """The picture uploaded, read whole, or a refusal (D20). The format comes from its content,
    and the size is known before the pixels are decoded."""
    if fichier.size > LOGO_MAX:
        raise ValidationError({"logo": [LOGO_GROS]})
    fichier.seek(0)
    contenu = fichier.read()
    if not contenu.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n")):
        raise ValidationError({"logo": [LOGO_FORMAT]})
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)
            image = Image.open(io.BytesIO(contenu), formats=("JPEG", "PNG"))
            trop_grand = max(image.size) > COTE_MAX
            if not trop_grand:
                image.load()
    except Image.DecompressionBombError:
        trop_grand = True
    except Exception as error:  # Pillow raises many kinds on a damaged file
        raise ValidationError({"logo": [LOGO_ABIME]}) from error
    if trop_grand:
        raise ValidationError({"logo": [LOGO_GRAND]})
    return contenu


@transaction.atomic
def enregistrer(data: dict, auteur, version: EnTeteBulletin | None = None) -> EnTeteBulletin:
    """Add a version, or correct one. data holds date_effet, adresse, logo (a file or None) and
    logo_arptc, to go back to the logo SyRH comes with."""
    # A closing about to be approved waits, or is waited for: services.valider() locks it too.
    list(
        Operation.objects.select_for_update().filter(
            type_operation=TypeOperation.CLOTURE_PAIE, statut__in=EN_COURS
        )
    )
    versions = list(EnTeteBulletin.objects.select_for_update())
    clos = dernier_mois_clos()
    if version is not None:
        version = next(v for v in versions if v.pk == version.pk)
        if motif := correction_refusee(version, versions, clos):
            raise ValidationError(motif)
    errors: dict[str, list[str]] = {}
    jour = data.get("date_effet")
    borne = limite(versions, clos)
    if not jour:
        errors["date_effet"] = [DATE_REQUISE]
    elif borne is not None and jour <= borne:
        errors["date_effet"] = [APRES_CLOTURE.format(mois=du_mois(clos), jour=fr(borne))]
    elif any(v.date_effet == jour for v in versions if version is None or v.pk != version.pk):
        errors["date_effet"] = [EN_TETE_EXISTE]
    adresse, logo = "", None
    for lire in (lambda: lire_adresse(data.get("adresse")),
                 lambda: lire_logo(data["logo"]) if data.get("logo") else None):  # fmt: skip
        try:
            valeur = lire()
        except ValidationError as error:
            errors.update(error.message_dict)
            continue
        if isinstance(valeur, bytes):
            logo = valeur
        elif valeur:
            adresse = valeur
    if errors:
        raise ValidationError(errors)

    if version is None:
        version = EnTeteBulletin(cree_par=auteur)
    version.date_effet, version.adresse, version.modifie_par = jour, adresse, auteur
    if logo is None:
        if data.get("logo_arptc"):
            version.logo = ""
        version.save()
        return version
    version.logo.save("logo", ContentFile(logo), save=False)
    try:
        with transaction.atomic():
            version.save()
    except Exception as error:
        version.logo.storage.delete(version.logo.name)  # no row, so no file
        if isinstance(error, IntegrityError):
            raise ValidationError({"date_effet": [EN_TETE_EXISTE]}) from error
        raise
    return version
