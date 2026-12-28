"""The second factor and the lock of the sign-in (specs/2026-12-28-hardening)."""

import base64
import hashlib
import hmac
import secrets
import struct
from datetime import timedelta
from urllib.parse import quote, urlencode

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from reportlab.graphics.barcode.qr import QrCodeWidget

from apps.audit import service
from apps.audit.models import COMPTES
from apps.core.messagerie import dechiffrer

from .models import EchecConnexion, User
from .roles import module_permission

# The time-based code of RFC 6238, as every phone application computes it (D1).
PAS = 30
CHIFFRES = 6

ECHECS_MAX = 5
VERROU = timedelta(minutes=15)
MODULES_SENSIBLES = ("paie", "social", "systeme")


def nouveau_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode()


def code_totp(secret: str, compteur: int) -> str:
    empreinte = hmac.digest(base64.b32decode(secret), struct.pack(">Q", compteur), hashlib.sha1)
    debut = empreinte[-1] & 0x0F
    nombre = struct.unpack(">I", empreinte[debut : debut + 4])[0] & 0x7FFFFFFF
    return f"{nombre % 10**CHIFFRES:0{CHIFFRES}}"


def compteur_du_code(secret: str, saisi: str, dernier: int = 0) -> int | None:
    """The interval the code belongs to, one before or after now at most; None when it is wrong
    or not later than the last one used (D4)."""
    maintenant = int(timezone.now().timestamp()) // PAS
    for compteur in (maintenant - 1, maintenant, maintenant + 1):
        attendu = code_totp(secret, compteur)
        if compteur > dernier and hmac.compare_digest(attendu.encode(), saisi.encode()):
            return compteur
    return None


def activation(user: User, secret: str) -> dict:
    """What a phone application needs: the key, and the QR code as the path of an SVG."""
    adresse = f"otpauth://totp/{quote(f'SyRH:{user.username}', safe=':')}?" + urlencode(
        {"secret": secret, "issuer": "SyRH"}
    )
    qr = QrCodeWidget(adresse, barLevel="M").qr
    qr.make()
    cote = range(qr.getModuleCount())
    trace = "".join(f"M{x} {y}h1v1h-1z" for y in cote for x in cote if qr.isDark(y, x))
    return {"secret": secret, "qr": {"cote": len(cote), "trace": trace}}


def double_requise(user: User) -> bool:
    """D2, D11."""
    if not settings.SYRH_DOUBLE_AUTHENTIFICATION:
        return False
    return (
        user.double_depuis is not None
        or user.is_staff
        or any(user.has_perm(module_permission(m)) for m in MODULES_SENSIBLES)
    )


def _enregistrer(user: User, auteur, **valeurs) -> None:
    champs = list(valeurs)
    before = service.snapshot(user, champs)
    for champ, valeur in valeurs.items():
        setattr(user, champ, valeur)
    user.save(update_fields=champs)
    service.record(
        user,
        service.Action.MODIFICATION,
        service.changes(User, before, service.snapshot(user, champs)),
        module=COMPTES,
        auteur=auteur,
    )


@transaction.atomic
def verifier(user: User, saisi: str, nouveau: str = "") -> bool:
    """Whether the code is right, once. `nouveau` is the encrypted secret of a set-up: the first
    right code saves it (D3)."""
    user = User.objects.select_for_update().get(pk=user.pk)
    compteur = compteur_du_code(
        dechiffrer(nouveau or user.double_secret), saisi, 0 if nouveau else user.double_compteur
    )
    if compteur is None:
        return False
    if nouveau:
        _enregistrer(user, user, double_secret=nouveau, double_depuis=timezone.now(),
                     double_compteur=compteur)  # fmt: skip
    else:
        user.double_compteur = compteur
        user.save(update_fields=["double_compteur"])
    return True


@transaction.atomic
def reinitialiser(user: User, auteur=None) -> None:
    """The next sign-in sets up a new phone (D5)."""
    _enregistrer(user, auteur, double_secret="", double_depuis=None, double_compteur=0)


# The lock (D6). It is on the name typed, known or not.


def _cle(identifiant: str) -> str:
    return identifiant.strip().casefold()[:150]


@transaction.atomic
def tenter(identifiant: str) -> bool:
    """Counts an attempt before it is checked, so that attempts made together do not pass the
    limit; False when the name is locked. `reussir` or `rendre` takes it back."""
    maintenant = timezone.now()
    EchecConnexion.objects.filter(dernier__lt=maintenant - timedelta(days=1)).delete()
    cle = _cle(identifiant)
    EchecConnexion.objects.get_or_create(identifiant=cle)
    lu = EchecConnexion.objects.select_for_update().filter(identifiant=cle).first()
    if lu is None:  # unlocked meanwhile
        return True
    if lu.verrouille_jusqua and lu.verrouille_jusqua > maintenant:
        return False
    if lu.verrouille_jusqua or maintenant - lu.dernier > VERROU:
        lu.echecs = 0
    lu.echecs += 1
    lu.dernier = maintenant
    lu.verrouille_jusqua = maintenant + VERROU if lu.echecs >= ECHECS_MAX else None
    lu.save()
    return True


def echouer(identifiant: str) -> bool:
    """After a failure: whether the name is now locked, which goes to the audit log."""
    lu = EchecConnexion.objects.filter(
        identifiant=_cle(identifiant), verrouille_jusqua__gt=timezone.now()
    ).first()
    if lu is None:
        return False
    user = User.objects.filter(username__iexact=identifiant.strip()).first()
    if user is not None:
        fin = timezone.localtime(lu.verrouille_jusqua)
        service.record(
            user,
            service.Action.MODIFICATION,
            [{
                "champ": "verrouillage", "libelle": f"connexion verrouillée, {ECHECS_MAX} échecs",
                "avant": None, "apres": f"jusqu'au {fin:%d/%m/%Y à %H:%M}",
            }],
            module=COMPTES,
        )  # fmt: skip
    return True


@transaction.atomic
def rendre(identifiant: str) -> None:
    """A right password, before the code: this attempt does not count, the earlier ones stay."""
    lu = EchecConnexion.objects.select_for_update().filter(identifiant=_cle(identifiant)).first()
    if lu is not None:
        lu.echecs = max(0, lu.echecs - 1)
        lu.verrouille_jusqua = None
        lu.save()


def reussir(identifiant: str) -> bool:
    """Forgets the failures; also the unlocking by the administrator."""
    return EchecConnexion.objects.filter(identifiant=_cle(identifiant)).delete()[0] > 0
