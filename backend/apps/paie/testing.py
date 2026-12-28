"""The month's statement for the tests of pay: frozen as releves.soumettre() does, then validated by
the author's superior, whatever the day the tests run."""

import io
from datetime import date
from unittest.mock import patch

from pypdf import PdfReader

from apps.agents import releves
from apps.agents.jours_paie import fin_du_mois
from apps.agents.models import ReleveAbsences
from apps.validations import services


def soumettre_releve(mois: date, auteur) -> ReleveAbsences:
    with patch("apps.agents.releves.timezone.localdate", return_value=fin_du_mois(mois)):
        return releves.soumettre(mois, auteur)


def transmettre(mois: date, auteur, valideur) -> ReleveAbsences:
    releve = soumettre_releve(mois, auteur)
    services.valider(releve.operation, valideur)
    return releve


def pages(contenu: bytes) -> list[str]:
    """The text of each page of a PDF, its non-breaking spaces made plain."""
    lecteur = PdfReader(io.BytesIO(contenu))
    return [page.extract_text().replace("\xa0", " ") for page in lecteur.pages]


def rangees(contenu: bytes) -> list[str]:
    return [" ".join(li.split()) for texte in pages(contenu) for li in texte.splitlines()]
