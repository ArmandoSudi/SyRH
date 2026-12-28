"""The mail account of SyRH (payslips by email D1 to D5, D14).

`Backend` is the default mailer: each time a connection is made (each `mailers.default`) it
reads ParametresMessagerie, so a change counts from the next email, the worker included (D5).
Without saved settings it is the mailer built from EMAIL_URL, the console without one (D1).

The password is encrypted with the keys of the documents (D2): never returned by the API,
never written to the audit log (it is masked there), and removed from every error message.
"""

from dataclasses import dataclass
from email.utils import formataddr

from cryptography.fernet import InvalidToken
from django.conf import settings
from django.core.mail import EmailMessage
from django.core.mail.backends.base import BaseEmailBackend
from django.utils.module_loading import import_string

from apps.audit.values import MASK

from .models import ParametresMessagerie, Securite
from .storage import fernet

SMTP = "django.core.mail.backends.smtp.EmailBackend"
CONSOLE = "django.core.mail.backends.console.EmailBackend"
# A mail server that does not answer must not hold the worker, nor the test (D3).
DELAI = 30

INDECHIFFRABLE = (
    "Le mot de passe de la messagerie ne peut pas être déchiffré : la clé de chiffrement a "
    "changé. Saisissez-le à nouveau dans « Messagerie »."
)
SUJET_ESSAI = "SyRH — message d'essai"
TEXTE_ESSAI = (
    "Ce message vérifie les paramètres de messagerie de SyRH. S'il vous parvient, les "
    "bulletins de paie et les alertes peuvent partir.\n\nSyRH"
)

SOURCES = {
    "syrh": "Les paramètres de « Messagerie »",
    "environnement": "Le serveur de l'environnement (EMAIL_URL)",
    "console": "Aucun serveur : les messages sont écrits dans le journal du service",
}


class MotDePasseIndechiffrable(Exception):
    """A stored password that none of the keys decrypts."""


def chiffrer(mot_de_passe: str) -> str:
    return fernet().encrypt(mot_de_passe.encode()).decode() if mot_de_passe else ""


def dechiffrer(chiffre: str) -> str:
    if not chiffre:
        return ""
    try:
        return fernet().decrypt(chiffre.encode()).decode()
    except InvalidToken as error:
        raise MotDePasseIndechiffrable(INDECHIFFRABLE) from error


def parametres() -> ParametresMessagerie | None:
    """The saved settings, or None: then the environment's are in force."""
    return ParametresMessagerie.objects.filter(pk=1).first()


@dataclass(frozen=True)
class Reglages:
    """The values a connection is made from, saved or typed (D3)."""

    hote: str
    port: int
    securite: str
    utilisateur: str
    mot_de_passe: str
    expediteur_adresse: str
    expediteur_nom: str

    @classmethod
    def de(cls, p: ParametresMessagerie) -> "Reglages":
        return cls(
            hote=p.hote,
            port=p.port,
            securite=p.securite,
            utilisateur=p.utilisateur,
            mot_de_passe=dechiffrer(p.mot_de_passe_chiffre),
            expediteur_adresse=p.expediteur_adresse,
            expediteur_nom=p.expediteur_nom,
        )

    @property
    def expediteur(self) -> str:
        return formataddr((self.expediteur_nom, self.expediteur_adresse))

    def options(self) -> dict:
        return {
            "host": self.hote,
            "port": self.port,
            "username": self.utilisateur,
            "password": self.mot_de_passe,
            "use_tls": self.securite == Securite.STARTTLS,
            "use_ssl": self.securite == Securite.SSL,
            "timeout": DELAI,
        }

    def masquer(self, texte: str) -> str:
        """An error message without the password (D2)."""
        return texte.replace(self.mot_de_passe, MASK) if self.mot_de_passe else texte


def _construire(config: dict, alias: str):
    return import_string(config.get("BACKEND", SMTP))(alias=alias, **config.get("OPTIONS", {}))


def source() -> str:
    """Where the emails go through now (D14): « syrh », « environnement » or « console »."""
    if parametres() is not None:
        return "syrh"
    config = settings.MAILERS.get("default", {})
    repli = config.get("OPTIONS", {}).get("repli", config)
    return "environnement" if repli.get("BACKEND", SMTP) == SMTP else "console"


class Backend(BaseEmailBackend):
    """The default mailer: SyRH's settings when saved, else `repli`, the EMAIL_URL one (D1, D5).

    The sender of a message left to DEFAULT_FROM_EMAIL becomes that of the settings."""

    def __init__(self, *, alias=None, repli=None, **kwargs):
        super().__init__(alias=alias, **kwargs)
        p = parametres()
        if p is None:
            self.expediteur = None
            self.interne = _construire(repli or {"BACKEND": CONSOLE}, alias)
        else:
            reglages = Reglages.de(p)
            self.expediteur = reglages.expediteur
            self.interne = _construire({"BACKEND": SMTP, "OPTIONS": reglages.options()}, alias)

    def open(self):
        return self.interne.open()

    def close(self):
        return self.interne.close()

    def send_messages(self, email_messages):
        if self.expediteur:
            for message in email_messages:
                if message.from_email == settings.DEFAULT_FROM_EMAIL:
                    message.from_email = self.expediteur
        return self.interne.send_messages(email_messages)


def essayer(reglages: Reglages, adresse: str) -> tuple[bool, str]:
    """Send a test email with these settings, saved or not (D3): (sent, what to show)."""
    interne = _construire({"BACKEND": SMTP, "OPTIONS": reglages.options()}, "essai")
    message = EmailMessage(
        SUJET_ESSAI, TEXTE_ESSAI, reglages.expediteur, [adresse], connection=interne
    )
    try:
        with interne:
            interne.send_messages([message])
    except Exception as error:  # noqa: BLE001 - the server's answer is what the page shows
        return False, reglages.masquer(raison(error))
    return True, f"Envoyé à {adresse}."


def raison(error: Exception) -> str:
    """The server's answer in a few words (D3, D11)."""
    import smtplib
    import socket
    import ssl

    if isinstance(error, smtplib.SMTPAuthenticationError):
        detail = error.smtp_error.decode(errors="replace") if error.smtp_error else ""
        return f"Le serveur refuse le compte ou le mot de passe ({error.smtp_code} {detail})."
    if isinstance(error, smtplib.SMTPRecipientsRefused):
        return "Le serveur refuse l'adresse du destinataire."
    if isinstance(error, smtplib.SMTPSenderRefused):
        return "Le serveur refuse l'adresse de l'expéditeur."
    if isinstance(error, ssl.SSLError):
        return f"La connexion sécurisée échoue : {error.reason or error}."
    if isinstance(error, socket.timeout | TimeoutError):
        return f"Le serveur ne répond pas en {DELAI} secondes."
    if isinstance(error, OSError | smtplib.SMTPConnectError | smtplib.SMTPServerDisconnected):
        return f"Le serveur est injoignable : {error}."
    if isinstance(error, MotDePasseIndechiffrable):
        return str(error)
    return f"{type(error).__name__} : {error}"
