"""Fictional price lists, for the demo data, the example files and the volume check (tariff grid
D23)."""

from decimal import Decimal
from io import BytesIO

from openpyxl import load_workbook

from .models import Prestataire, Tarif
from .tarifs_fichier import modele


def _lignes(devise: str, *actes: tuple[str, str, str, str]) -> list[dict]:
    return [
        {"code": code, "libelle": libelle, "categorie": categorie, "prix": Decimal(prix),
         "devise": devise}
        for code, libelle, categorie, prix in actes
    ]  # fmt: skip


HOPITAL = _lignes(
    "USD",
    ("C001", "Consultation de médecine générale", "Consultations", "20.00"),
    ("C002", "Consultation de spécialiste", "Consultations", "35.00"),
    ("C003", "Consultation de pédiatrie", "Consultations", "30.00"),
    ("H001", "Journée d'hospitalisation, chambre commune", "Hospitalisation", "45.00"),
    ("H002", "Journée d'hospitalisation, chambre privée", "Hospitalisation", "90.00"),
    ("I001", "Radiographie du thorax", "Imagerie", "35.00"),
    ("I002", "Échographie abdominale", "Imagerie", "50.00"),
    ("L001", "Hémogramme complet", "Laboratoire", "15.00"),
    ("L002", "Glycémie", "Laboratoire", "8.00"),
    ("L003", "Goutte épaisse", "Laboratoire", "6.00"),
    ("M001", "Accouchement normal", "Maternité", "350.00"),
    ("S001", "Petite chirurgie", "Chirurgie", "120.00"),
)
PHARMACIE = _lignes(
    "CDF",
    ("0012", "Paracétamol 500 mg, boîte de 20", "Antalgiques", "4500.00"),
    ("0015", "Ibuprofène 400 mg, boîte de 20", "Antalgiques", "7000.00"),
    ("0031", "Amoxicilline 500 mg, boîte de 12", "Antibiotiques", "12500.00"),
    ("0044", "Artéméther-luméfantrine, adulte", "Antipaludéens", "18000.00"),
    ("0058", "Sels de réhydratation orale, sachet", "", "1500.00"),
)


def suivante(actes: list[dict], prix: dict[str, str], sans: tuple[str, ...], ajouts: list[dict]):
    """The next version: other prices, some acts gone, others new."""
    gardes = [a for a in actes if a["code"] not in sans]
    changes = [{**a, "prix": Decimal(prix.get(a["code"], a["prix"]))} for a in gardes]
    return [*changes, *ajouts]


HOPITAL_2 = suivante(
    HOPITAL,
    {"C001": "25.00", "C002": "40.00", "H002": "85.00", "I001": "38.50"},
    ("L003",),
    _lignes(
        "USD",
        ("I003", "Scanner cérébral", "Imagerie", "220.00"),
        ("L004", "Test rapide du paludisme", "Laboratoire", "5.00"),
    ),
)
HOPITAL_3 = suivante(
    HOPITAL_2,
    {"C001": "27.50", "I003": "200.00"},
    ("S001",),
    _lignes("USD", ("C004", "Consultation de cardiologie", "Consultations", "45.00")),
)


def fichier(prestataire: Prestataire, actes: list[dict], *, erreurs: bool = False) -> bytes:
    """The template filled as a hospital's price list; with four errors to correct if asked."""
    contenu = modele(prestataire, [Tarif(**acte) for acte in actes])
    if not erreurs:
        return contenu
    wb = load_workbook(BytesIO(contenu))
    ws = wb.worksheets[0]
    ws["A3"] = ws["A2"].value  # a code twice
    ws["B4"] = None
    ws["D5"] = "à voir"
    ws["E6"] = "EUR"
    sortie = BytesIO()
    wb.save(sortie)
    return sortie.getvalue()
