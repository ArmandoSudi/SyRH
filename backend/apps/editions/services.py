"""Issuing, printing and cancelling the documents (D7 to D11). The only writer of
`DocumentEdite`."""

from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.db.models import Max
from django.utils import timezone

from apps.agents.models import Agent
from apps.paie.en_tetes import version_du_mois
from apps.paie.models import EnTeteBulletin

from . import champs
from .models import DocumentEdite, ModeleDocument
from .pdf import Page, produire

VERROU = 0x53795248_0901  # pg_advisory_xact_lock key: "SyRH" + 9.1
HORS_USAGE = "Ce modèle n'est plus en usage."
INCOMPLET = "Complétez le texte avant d'éditer : {manques}."
MOTIF = "Indiquez le motif."
DEJA_ANNULE = "Ce document est déjà annulé."
EXEMPLE = "EXEMPLE"


def preparer(modele: ModeleDocument, agent: Agent) -> dict[str, str]:
    """The texts for this agent, to read and complete before issuing (D7, D8)."""
    if not modele.actif:
        raise ValidationError({"modele": [HORS_USAGE]})
    dossier = champs.Dossier(agent)
    return {
        nom: champs.remplir(getattr(modele, nom), dossier)
        for nom in ("titre", "corps", "signataire")
    }


@transaction.atomic
def editer(modele: ModeleDocument, agent: Agent, textes: dict[str, str], auteur) -> DocumentEdite:
    if not modele.actif:
        raise ValidationError({"modele": [HORS_USAGE]})
    for nom, texte in textes.items():
        if manques := dict.fromkeys(champs.MANQUANT.findall(texte)):
            raise ValidationError({nom: [INCOMPLET.format(manques=", ".join(manques))]})
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [VERROU])
    jour = timezone.localdate()
    dernier = DocumentEdite.objects.filter(modele=modele, annee=jour.year).aggregate(n=Max("rang"))
    rang = (dernier["n"] or 0) + 1
    document = DocumentEdite(
        agent=agent, modele=modele, annee=jour.year, rang=rang, jour=jour,
        numero=f"{modele.code}/{rang:04d}/{jour.year}", cree_par=auteur, modifie_par=auteur,
        **textes,
    )  # fmt: skip
    document.full_clean()
    document.save()
    return document


@transaction.atomic
def annuler(document: DocumentEdite, motif: str, auteur) -> DocumentEdite:
    document = DocumentEdite.objects.select_for_update(of=("self",)).get(pk=document.pk)
    motif = " ".join(motif.split())
    if not motif:
        raise ValidationError({"motif": [MOTIF]})
    if document.motif_annulation:
        raise ValidationError(DEJA_ANNULE)
    document.motif_annulation = motif
    document.modifie_par = auteur
    document.full_clean()
    document.save()
    return document


def _adresse(jour) -> str:
    """The ARPTC's address that day: the one that heads the payslips of the month."""
    version = version_du_mois(jour, EnTeteBulletin.objects.all())
    return version.adresse if version else ""


def imprimer(document: DocumentEdite) -> bytes:
    return produire(Page(
        numero=document.numero, jour=document.jour, titre=document.titre, corps=document.corps,
        signataire=document.signataire, adresse=_adresse(document.jour),
        annule=bool(document.motif_annulation),
    ))  # fmt: skip


def essayer(textes: dict[str, str]) -> bytes:
    """The PDF of a template being typed, for an invented agent (D5)."""
    if erreurs := {nom: e for nom, texte in textes.items() if (e := champs.verifier(texte))}:
        raise ValidationError(erreurs)
    jour = timezone.localdate()
    remplis = {nom: champs.exemple(texte) for nom, texte in textes.items()}
    return produire(Page(numero=EXEMPLE, jour=jour, adresse=_adresse(jour), **remplis))
