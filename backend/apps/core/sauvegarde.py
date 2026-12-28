"""The daily backup and its restore test (specs/2026-12-28-backups).

Three folders under SYRH_SAUVEGARDE_DOSSIER: `base` holds the encrypted dumps, `documents` the
documents as they are stored, and `etat.json` tells what was done. The tools are those of the
server: pg_dump, pg_restore, gpg, rsync.
"""

import json
import os
import subprocess
import tempfile
from collections.abc import Iterable
from datetime import datetime, timedelta
from pathlib import Path

import psycopg
from cryptography.fernet import InvalidToken
from django.apps import apps
from django.conf import settings
from django.core.mail import EmailMessage, mailers
from django.db import connection, models
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from psycopg import sql

from .storage import EncryptedFileSystemStorage, fernet

NON_CONFIGUREE = (
    "Les sauvegardes ne sont pas configurées : SYRH_SAUVEGARDE_DOSSIER et "
    "SYRH_SAUVEGARDE_PHRASE (docs/deployment.md)."
)
JOURS_GARDES = 30
MOIS_GARDES = 12
AGE_MAX = timedelta(hours=26)
ESSAI_MAX = timedelta(days=100)
ECHANTILLON = 50
SUFFIXE = ".dump.gpg"
FORMAT = "%Y%m%d-%H%M%S"


class SauvegardeEchouee(Exception):
    pass


def configuree() -> bool:
    return bool(settings.SYRH_SAUVEGARDE_DOSSIER and settings.SYRH_SAUVEGARDE_PHRASE)


def _dossier() -> Path:
    if not configuree():
        raise SauvegardeEchouee(NON_CONFIGUREE)
    return Path(settings.SYRH_SAUVEGARDE_DOSSIER)


def lire_etat() -> dict:
    """`sauvegarde`: the last one tried; `reussie`: the last that worked; `essai`: the last test."""
    try:
        return json.loads((_dossier() / "etat.json").read_text())
    except FileNotFoundError:
        return {}


def _noter(**valeurs) -> None:
    chemin = _dossier() / "etat.json"
    temporaire = chemin.with_suffix(".partiel")
    temporaire.write_text(json.dumps(lire_etat() | valeurs, indent=1, ensure_ascii=False))
    temporaire.replace(chemin)


# The tools.


def _acces(base: str | None = None) -> dict[str, str]:
    """The database of Django for the tools of PostgreSQL, the password out of the command."""
    db = connection.settings_dict
    acces = {
        "PGHOST": db["HOST"], "PGPORT": db["PORT"], "PGUSER": db["USER"],
        "PGPASSWORD": db["PASSWORD"], "PGDATABASE": base or db["NAME"],
    }  # fmt: skip
    return {nom: str(valeur) for nom, valeur in acces.items() if valeur}


def _enchainer(*commandes: list[str], base: str | None = None) -> bytes:
    """Runs the commands, each reading the one before, and gives the output of the last. The first
    that failed is told."""
    with tempfile.TemporaryDirectory(prefix="syrh-gpg-") as trousseau:
        env = os.environ | _acces(base) | {"GNUPGHOME": trousseau, "LC_ALL": "C.UTF-8"}
        with tempfile.TemporaryFile() as erreurs:
            lances: list[subprocess.Popen] = []
            for commande in commandes:
                entree = lances[-1].stdout if lances else subprocess.DEVNULL
                try:
                    lances.append(
                        subprocess.Popen(
                            commande, stdin=entree, stdout=subprocess.PIPE, stderr=erreurs, env=env
                        )
                    )
                except FileNotFoundError as error:
                    for lance in lances:
                        lance.kill()
                        lance.wait()
                    raise SauvegardeEchouee(f"{commande[0]} n'est pas installé.") from error
                if lances[1:]:
                    lances[-2].stdout.close()  # so that it stops when the next one does
            sortie = lances[-1].communicate()[0]
            codes = [lance.wait() for lance in lances]
            if any(codes):
                erreurs.seek(0)
                texte = erreurs.read().decode(errors="replace").strip()
                rate = next(c[0] for c, code in zip(commandes, codes, strict=True) if code)
                raise SauvegardeEchouee(f"{rate} : {texte[-1000:] or 'échec sans message'}")
    return sortie


def _gpg(*options: str) -> list[str]:
    return ["gpg", "--batch", "--quiet", "--yes", "--pinentry-mode", "loopback",
            "--passphrase-file", str(settings.SYRH_SAUVEGARDE_PHRASE), *options]  # fmt: skip


def _dechiffrer(fichier: Path) -> list[str]:
    return _gpg("--decrypt", str(fichier))


def _copier(source: Path, cible: str) -> None:
    """What is new, without removing anything there."""
    _enchainer(["rsync", "-a", f"{source}/", cible])


# The backup.


def sauvegarder() -> dict:
    """D1 to D5. Raises after writing the failure in the state."""
    dossier = _dossier()
    for sous in ("base", "documents"):
        (dossier / sous).mkdir(mode=0o700, parents=True, exist_ok=True)
    debut = timezone.now()
    nom = f"syrh-{timezone.localtime(debut).strftime(FORMAT)}{SUFFIXE}"
    partiel = dossier / "base" / f".{nom}.partiel"
    faite = {"debut": debut.isoformat(), "fichier": nom, "ok": False, "erreur": ""}
    try:
        partiel.touch(mode=0o600)
        _enchainer(
            ["pg_dump", "--format=custom", "--no-owner", "--no-privileges"],
            _gpg("--symmetric", "--cipher-algo", "AES256", "--output", str(partiel)),
        )
        # D3: read to the end. `--list` stops after the contents, which breaks the pipe.
        _enchainer(_dechiffrer(partiel), ["pg_restore", "--file", os.devnull])
        documents = Path(settings.SYRH_DOCUMENT_ROOT)
        if documents.exists():
            _copier(documents, str(dossier / "documents"))
        partiel.replace(dossier / "base" / nom)
    except SauvegardeEchouee as error:
        partiel.unlink(missing_ok=True)
        _noter(sauvegarde=faite | {"erreur": str(error)})
        raise
    faite |= {"ok": True, "taille": (dossier / "base" / nom).stat().st_size,
              "fin": timezone.now().isoformat(), "copie": copier_ailleurs()}  # fmt: skip
    _noter(sauvegarde=faite, reussie=faite)
    oublier()
    return faite


def copier_ailleurs() -> dict:
    """D5: a failure is told, the backup stays."""
    cible = settings.SYRH_SAUVEGARDE_DISTANTE
    if not cible:
        return {"ok": False, "erreur": "Aucune copie hors site n'est configurée."}
    try:
        for sous in ("base", "documents"):
            _copier(_dossier() / sous, f"{cible.rstrip('/')}/{sous}/")
    except SauvegardeEchouee as error:
        return {"ok": False, "erreur": str(error)}
    return {"ok": True, "erreur": ""}


def _date(fichier: Path) -> datetime:
    return datetime.strptime(fichier.name.removeprefix("syrh-").removesuffix(SUFFIXE), FORMAT)


def fichiers(dossier: Path) -> list[Path]:
    """The dumps, the latest last."""
    return sorted((dossier / "base").glob(f"syrh-*{SUFFIXE}"))


def oublier() -> list[Path]:
    """Removes what D4 does not keep: the last thirty days, the first of each of twelve months."""
    tous = fichiers(_dossier())
    jours = sorted({_date(f).date() for f in tous})[-JOURS_GARDES:]
    premiers: dict[str, Path] = {}
    for fichier in tous:
        premiers.setdefault(f"{_date(fichier):%Y-%m}", fichier)
    gardes = {premiers[mois] for mois in sorted(premiers)[-MOIS_GARDES:]}
    retires = [f for f in tous if f not in gardes and _date(f).date() not in jours]
    for fichier in retires:
        fichier.unlink()
    return retires


# The test.


def essayer(source: str = "") -> dict:
    """D6: restores the last backup of `source`, or of this server, then removes it."""
    dossier = Path(source) if source else _dossier()
    debut = timezone.now()
    fait = {"debut": debut.isoformat(), "fichier": "", "source": source, "ok": False, "erreur": ""}
    base = f"{connection.settings_dict['NAME']}_essai_restauration"
    try:
        tous = fichiers(dossier)
        if not tous:
            raise SauvegardeEchouee(f"Aucune sauvegarde dans {dossier}.")
        fait["fichier"] = tous[-1].name
        _creer_base(base)
        try:
            restaurer(tous[-1], base)
            with psycopg.connect(**connection.get_connection_params() | {"dbname": base}) as lue:
                fait |= _controler(lue, dossier / "documents")
        finally:
            _supprimer_base(base)
        fait |= {"ok": True, "secondes": round((timezone.now() - debut).total_seconds())}
    except (SauvegardeEchouee, psycopg.Error) as error:
        fait["erreur"] = str(error)
        _noter(essai=fait)
        raise SauvegardeEchouee(str(error)) from error
    _noter(essai=fait)
    return fait


def restaurer(fichier: Path, base: str) -> None:
    _enchainer(
        _dechiffrer(fichier),
        ["pg_restore", "--no-owner", "--no-privileges", "--exit-on-error", "--dbname", base],
        base=base,
    )


def _serveur(*requetes: sql.Composed) -> None:
    acces = connection.get_connection_params() | {"dbname": "postgres"}
    with psycopg.connect(**acces, autocommit=True) as serveur:
        for requete in requetes:
            serveur.execute(requete)


def _supprimer_base(base: str) -> None:
    _serveur(sql.SQL("DROP DATABASE IF EXISTS {}").format(sql.Identifier(base)))


def _creer_base(base: str) -> None:
    nom = sql.Identifier(base)
    _serveur(
        sql.SQL("DROP DATABASE IF EXISTS {}").format(nom),
        sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(nom),
    )


def _controler(lue: psycopg.Connection, documents: Path) -> dict:
    tables = [t for (t,) in lue.execute(
        "SELECT tablename FROM pg_tables WHERE schemaname = 'public'").fetchall()]  # fmt: skip
    if "auth_group" not in tables or not _compter(lue, "auth_group"):
        raise SauvegardeEchouee("La base restaurée est vide.")
    lignes = sum(_compter(lue, table) for table in tables)
    noms = []
    for table, colonne in colonnes_de_fichiers():
        if table in tables:
            requete = sql.SQL("SELECT {0} FROM {1} WHERE {0} <> '' ORDER BY id").format(
                sql.Identifier(colonne), sql.Identifier(table)
            )
            noms += [nom for (nom,) in lue.execute(requete).fetchall()]
    controler_documents(noms, documents)
    return {"tables": len(tables), "lignes": lignes, "documents": len(noms)}


def _compter(lue: psycopg.Connection, table: str) -> int:
    requete = sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(table))
    return lue.execute(requete).fetchone()[0]


def colonnes_de_fichiers() -> list[tuple[str, str]]:
    """Every column that names an encrypted document."""
    return [
        (modele._meta.db_table, champ.column)
        for modele in apps.get_models()
        for champ in modele._meta.local_concrete_fields
        if isinstance(champ, models.FileField)
        and isinstance(champ.storage, EncryptedFileSystemStorage)
    ]


def controler_documents(noms: Iterable[str], dossier: Path) -> None:
    """All are there; the latest decrypt."""
    noms = list(noms)
    absents = [nom for nom in noms if not (dossier / nom).is_file()]
    if absents:
        raise SauvegardeEchouee(f"{len(absents)} document(s) absent(s), dont {absents[0]}.")
    cles = fernet()
    for nom in noms[-ECHANTILLON:]:
        try:
            cles.decrypt((dossier / nom).read_bytes())
        except InvalidToken as error:
            raise SauvegardeEchouee(f"Le document {nom} ne se déchiffre pas.") from error


# What is missing (D7).


def problemes() -> list[str]:
    if not configuree():
        return [NON_CONFIGUREE]
    etat, maintenant = lire_etat(), timezone.now()
    dits = []
    derniere, reussie, essai = (etat.get(cle) or {} for cle in ("sauvegarde", "reussie", "essai"))
    if derniere and not derniere["ok"]:
        dits.append(f"La dernière sauvegarde a échoué : {derniere['erreur']}")
    if not reussie:
        dits.append("Aucune sauvegarde n'a encore réussi.")
    else:
        if maintenant - parse_datetime(reussie["debut"]) > AGE_MAX:
            dits.append("La dernière sauvegarde réussie a plus de 26 heures.")
        if not reussie["copie"]["ok"]:
            dits.append(f"Pas de copie hors site : {reussie['copie']['erreur']}")
    if not essai:
        dits.append("La restauration n'a jamais été essayée.")
    elif not essai["ok"]:
        dits.append(f"Le dernier essai de restauration a échoué : {essai['erreur']}")
    elif maintenant - parse_datetime(essai["debut"]) > ESSAI_MAX:
        dits.append("Le dernier essai de restauration a plus de 100 jours.")
    return dits


def prevenir() -> list[str]:
    """Writes the problems to the Administrateur système; nothing when all is well."""
    from django.contrib.auth import get_user_model

    from apps.accounts.roles import module_permission

    dits = problemes()
    if dits:
        adresses = [
            user.email
            for user in get_user_model()
            .objects.with_perm(module_permission("systeme"), include_superusers=True,
                               backend="django.contrib.auth.backends.ModelBackend")
            .exclude(email="")
        ]  # fmt: skip
        if adresses:
            corps = "\n".join(["Les sauvegardes de SyRH demandent votre attention :", "",
                               *(f"- {dit}" for dit in dits), "",
                               f"Voir « Système » : {settings.SYRH_URL}/systeme"])  # fmt: skip
            with mailers.default as mailer:
                mailer.send_messages(
                    [EmailMessage("SyRH : sauvegardes à vérifier", corps, to=adresses)]
                )
    return dits
