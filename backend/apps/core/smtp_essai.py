"""A small SMTP server for tests, the demo and the walkthrough (payslips by email, validation).

It speaks just enough SMTP for smtplib: EHLO, AUTH PLAIN and LOGIN, MAIL, RCPT, DATA, RSET,
NOOP, QUIT, without TLS. It keeps what it receives, refuses a wrong password, and refuses the
recipients listed in `refuses`. Never for production: it is not a mail server.
"""

import base64
import socketserver
import threading
from dataclasses import dataclass, field
from email import message_from_bytes, policy
from email.message import EmailMessage


@dataclass
class Recu:
    expediteur: str
    destinataires: list[str]
    donnees: bytes

    @property
    def message(self) -> EmailMessage:
        return message_from_bytes(self.donnees, policy=policy.default)


@dataclass
class Etat:
    utilisateur: str = ""
    mot_de_passe: str = ""
    refuses: set[str] = field(default_factory=set)
    recus: list[Recu] = field(default_factory=list)
    verrou: threading.Lock = field(default_factory=threading.Lock)


class _Session(socketserver.StreamRequestHandler):
    etat: Etat

    def ecrire(self, ligne: str):
        self.wfile.write(f"{ligne}\r\n".encode())

    def lire(self) -> str:
        return self.rfile.readline().decode(errors="replace").rstrip("\r\n")

    def authentifier(self, utilisateur: str, mot_de_passe: str) -> None:
        if (utilisateur, mot_de_passe) == (self.etat.utilisateur, self.etat.mot_de_passe):
            self.authentifie = True
            self.ecrire("235 2.7.0 Authentication successful")
        else:
            self.ecrire("535 5.7.8 Authentication credentials invalid")

    def handle(self):
        exige = bool(self.etat.utilisateur)
        self.authentifie = False
        expediteur, destinataires = None, []
        self.ecrire("220 syrh-essai ESMTP")
        while True:
            ligne = self.lire()
            if not ligne and self.rfile.closed:
                return
            commande = ligne.split(" ", 1)[0].upper()
            argument = ligne[len(commande) :].strip()
            if commande in ("EHLO", "HELO"):
                self.ecrire("250-syrh-essai")
                self.ecrire("250-AUTH PLAIN LOGIN")
                self.ecrire("250 8BITMIME")
            elif commande == "AUTH":
                mecanisme, _, initial = argument.partition(" ")
                if mecanisme.upper() == "PLAIN":
                    if not initial:
                        self.ecrire("334 ")
                        initial = self.lire()
                    _, utilisateur, mot_de_passe = (
                        base64.b64decode(initial).decode().split("\0") + ["", ""]
                    )[:3]
                    self.authentifier(utilisateur, mot_de_passe)
                elif mecanisme.upper() == "LOGIN":
                    self.ecrire("334 VXNlcm5hbWU6")
                    utilisateur = base64.b64decode(self.lire()).decode()
                    self.ecrire("334 UGFzc3dvcmQ6")
                    mot_de_passe = base64.b64decode(self.lire()).decode()
                    self.authentifier(utilisateur, mot_de_passe)
                else:
                    self.ecrire("504 5.5.4 Unrecognized authentication type")
            elif commande == "MAIL":
                if exige and not self.authentifie:
                    self.ecrire("530 5.7.0 Authentication required")
                    continue
                expediteur, destinataires = argument.split(":", 1)[1].strip(" <>"), []
                self.ecrire("250 OK")
            elif commande == "RCPT":
                adresse = argument.split(":", 1)[1].strip(" <>")
                if adresse in self.etat.refuses:
                    self.ecrire("550 5.1.1 Mailbox unavailable")
                else:
                    destinataires.append(adresse)
                    self.ecrire("250 OK")
            elif commande == "DATA":
                self.ecrire("354 End data with <CR><LF>.<CR><LF>")
                lignes = []
                while (brute := self.rfile.readline()) not in (b".\r\n", b".\n", b""):
                    lignes.append(brute[1:] if brute.startswith(b"..") else brute)
                with self.etat.verrou:
                    self.etat.recus.append(Recu(expediteur, destinataires, b"".join(lignes)))
                expediteur, destinataires = None, []
                self.ecrire("250 OK queued")
            elif commande in ("RSET", "NOOP"):
                self.ecrire("250 OK")
            elif commande == "QUIT":
                self.ecrire("221 Bye")
                return
            elif not ligne:
                return
            else:
                self.ecrire("502 5.5.2 Command not implemented")


class _Serveur(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


class ServeurEssai:
    """with ServeurEssai(utilisateur="u", mot_de_passe="p") as s: ... s.port, s.recus."""

    def __init__(self, utilisateur="", mot_de_passe="", refuses=(), port=0, hote="127.0.0.1"):
        self.etat = Etat(utilisateur, mot_de_passe, set(refuses))
        session = type("Session", (_Session,), {"etat": self.etat})
        self.serveur = _Serveur((hote, port), session)
        self.hote, self.port = self.serveur.server_address[:2]
        self.fil = threading.Thread(target=self.serveur.serve_forever, daemon=True)

    @property
    def recus(self) -> list[Recu]:
        return self.etat.recus

    def demarrer(self) -> "ServeurEssai":
        self.fil.start()
        return self

    def arreter(self) -> None:
        self.serveur.shutdown()
        self.serveur.server_close()

    def __enter__(self):
        return self.demarrer()

    def __exit__(self, *exc):
        self.arreter()


# The demo's mail settings point to this server, started by `serveur_smtp_essai`.
DEMO_PORT = 2525
DEMO_UTILISATEUR = "syrh-demo"
DEMO_MOT_DE_PASSE = "demo-messagerie"
