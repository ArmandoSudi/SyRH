"""The control of a provider's invoice (specs/2026-12-28-invoice-control): each line against the
voucher it names and the price list of the day of the care. Computed from the records as they
stand (D1), until the invoice is submitted: then read from what its submission kept
(specs/2026-12-28-dispute-statement D4). It writes nothing."""

import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from io import BytesIO

from django.db import models
from openpyxl import Workbook

from apps.core.classeurs import ecrire_entete, ecrire_texte
from apps.referentiels.models import fr

from .models import FIGEES, AnnulationBon, BonDeSoins, FactureSoins, LigneFacture
from .tarifs import LecteurDePrix
from .tarifs_fichier import FOND

ZERO = Decimal(0)


class Anomalie(models.TextChoices):
    SANS_BON = "sans_bon", "Sans bon"
    DEJA_FACTURE = "deja_facture", "Bon déjà facturé"
    BON_ANNULE = "bon_annule", "Bon annulé"
    HORS_VALIDITE = "hors_validite", "Hors validité"
    PATIENT = "patient", "Autre patient"
    PRESTATAIRE = "prestataire", "Autre prestataire"
    HORS_GRILLE = "hors_grille", "Acte hors grille"
    DEVISE = "devise", "Autre devise"
    PRIX = "prix", "Prix trop élevé"
    CALCUL = "calcul", "Erreur de calcul"


DECIDEE = "decidee"  # not an anomaly: the lines Social decided on

# These two contest the excess only, the others the whole line (D3).
PARTIELLES = {Anomalie.PRIX, Anomalie.CALCUL}


@dataclass
class LigneControlee:
    ligne: LigneFacture
    # The voucher it names, right or wrong for the rest.
    bon: BonDeSoins | None
    admis: Decimal = ZERO
    anomalies: list[tuple[Anomalie, str]] = field(default_factory=list)

    @property
    def conteste(self) -> Decimal:
        return self.ligne.montant - self.admis


@dataclass
class Controle:
    facture: FactureSoins
    lignes: list[LigneControlee]

    @property
    def somme(self) -> Decimal:
        return sum((c.ligne.montant for c in self.lignes), ZERO)

    @property
    def ecart_total(self) -> Decimal:
        """What the total written has above the sum of the lines, or below (D7)."""
        return self.facture.total_annonce - self.somme

    @property
    def admis(self) -> Decimal:
        return sum((c.admis for c in self.lignes), ZERO)

    @property
    def a_payer(self) -> Decimal:
        """Never more than the total the provider wrote (dispute statement D2)."""
        return min(self.admis, self.facture.total_annonce)

    @property
    def conteste(self) -> Decimal:
        return self.facture.total_annonce - self.a_payer

    @property
    def en_anomalie(self) -> list[LigneControlee]:
        return [c for c in self.lignes if c.anomalies]

    @property
    def a_montrer(self) -> list[LigneControlee]:
        """The lines with an anomaly, or on which Social decided."""
        return [c for c in self.lignes if c.anomalies or c.ligne.admis is not None]

    def compte(self) -> list[dict]:
        """The number of lines by anomaly, in their order."""
        nombres = Counter(code for c in self.lignes for code, _ in c.anomalies)
        decidees = sum(c.ligne.admis is not None for c in self.lignes)
        decision = {"code": DECIDEE, "libelle": "Décidées par le Social", "nombre": decidees}
        return [
            *([decision] if decidees else []),
            *(
                {"code": a.value, "libelle": a.label, "nombre": nombres[a]}
                for a in Anomalie
                if nombres[a]
            ),
        ]


def _mots(nom: str) -> set[str]:
    nu = unicodedata.normalize("NFD", nom.casefold())
    lettres = "".join(c if c.isalnum() else " " for c in nu if not unicodedata.combining(c))
    return set(lettres.split())


def meme_personne(ecrit: str, nom: str) -> bool:
    """D4."""
    lus, attendus = _mots(ecrit), _mots(nom)
    return lus == attendus or (len(lus) >= 2 and lus <= attendus)


def _deja_factures(facture: FactureSoins, numeros: set[str]) -> dict[str, str]:
    """The vouchers on an invoice recorded before this one, or submitted, with its number."""
    lues = (
        LigneFacture.objects.facturees()
        .filter(numero_bon__in=numeros)
        .filter(models.Q(facture__lt=facture.pk) | models.Q(facture__operation__statut__in=FIGEES))
        .exclude(facture=facture.pk)
        .order_by("-facture")
        .values_list("numero_bon", "facture__numero", "facture__prestataire__nom")
    )
    return {bon: f"{numero} de {nom}" for bon, numero, nom in lues}


def controler(facture: FactureSoins) -> Controle:
    lignes = list(facture.lignes.filter(retiree=False).order_by("rang"))
    numeros = {ligne.numero_bon for ligne in lignes} - {""}
    bons = {b.numero: b for b in BonDeSoins.objects.emis().filter(numero__in=numeros)}
    if facture.figee:
        return Controle(facture, [
            LigneControlee(ligne, bons.get(ligne.numero_bon), ligne.retenu,
                           [(Anomalie(code), texte) for code, texte in ligne.constats])
            for ligne in lignes
        ])  # fmt: skip
    annules = set(
        AnnulationBon.objects.filter(bon__numero__in=numeros).values_list("bon_id", flat=True)
    )
    deja = _deja_factures(facture, numeros)
    prix = LecteurDePrix(facture.prestataire, (ligne.code for ligne in lignes))

    controlees, vues = [], {}
    for ligne in lignes:
        A, trouvees = Anomalie, []
        bon = bons.get(ligne.numero_bon)
        if bon is None:
            trouvees.append((
                A.SANS_BON,
                f"Aucun bon valable ne porte le numéro {ligne.numero_bon}."
                if ligne.numero_bon
                else "La ligne ne donne pas de numéro de bon.",
            ))  # fmt: skip
        else:
            trouvees += _face_au_bon(ligne, bon, annules)
            if ligne.numero_bon in deja:
                trouvees.append(
                    (A.DEJA_FACTURE, f"Bon déjà sur la facture {deja[ligne.numero_bon]}.")
                )
            cle = (ligne.numero_bon, ligne.code or ligne.libelle.casefold(), ligne.date_soins)
            if cle in vues:
                texte = f"Même bon, même acte et même jour que la ligne {vues[cle]}."
                trouvees.append((A.DEJA_FACTURE, texte))
            vues.setdefault(cle, len(controlees) + 1)
        trouvees += _face_a_la_grille(ligne, facture, prix)
        controlee = LigneControlee(ligne, bon, anomalies=trouvees)
        controlee.admis = ligne.admis if ligne.admis is not None else _admis(ligne, prix, trouvees)
        controlees.append(controlee)
    return Controle(facture, controlees)


def _face_au_bon(ligne: LigneFacture, bon: BonDeSoins, annules: set[int]):
    if bon.pk in annules:
        yield Anomalie.BON_ANNULE, "Ce bon est annulé."
    debut = bon.date_soins if bon.urgence else bon.date_emission
    if not debut <= ligne.date_soins <= bon.date_fin:
        jours = (
            f"le {fr(debut)}" if debut == bon.date_fin else f"du {fr(debut)} au {fr(bon.date_fin)}"
        )
        yield Anomalie.HORS_VALIDITE, f"Le bon est valable {jours}."
    if not meme_personne(ligne.patient, bon.beneficiaire_nom):
        yield Anomalie.PATIENT, f"Le bon est au nom de {bon.beneficiaire_nom}."
    if bon.prestataire_id != ligne.facture.prestataire_id:
        yield Anomalie.PRESTATAIRE, f"Le bon est pour {bon.prestataire_nom}."


def _face_a_la_grille(ligne: LigneFacture, facture: FactureSoins, prix: LecteurDePrix):
    tarif = prix.prix(ligne.code, ligne.date_soins)
    if prix.grille(ligne.date_soins) is None:
        yield Anomalie.HORS_GRILLE, f"Aucune grille tarifaire au {fr(ligne.date_soins)}."
    elif not ligne.code:
        yield Anomalie.HORS_GRILLE, "La ligne ne donne pas de code d'acte."
    elif tarif is None:
        yield Anomalie.HORS_GRILLE, f"L'acte {ligne.code} n'est pas dans la grille de ce jour."
    elif tarif.devise != facture.devise:
        yield Anomalie.DEVISE, f"La grille donne {nombre(tarif.prix)} {tarif.devise}."
    elif ligne.prix_unitaire > tarif.prix:
        yield Anomalie.PRIX, f"La grille donne {nombre(tarif.prix)} {tarif.devise}."
    juste = produit(ligne.quantite, ligne.prix_unitaire)
    if ligne.montant != juste:
        yield Anomalie.CALCUL, f"Quantité × prix unitaire donne {nombre(juste)} {facture.devise}."


def produit(quantite: Decimal, prix: Decimal) -> Decimal:
    return (quantite * prix).quantize(Decimal("0.01"), ROUND_HALF_UP)


def nombre(valeur: Decimal) -> str:
    return f"{valeur:,.2f}".replace(",", " ").replace(".", ",")


def _admis(ligne: LigneFacture, prix: LecteurDePrix, trouvees) -> Decimal:
    """D6."""
    if any(code not in PARTIELLES for code, _ in trouvees):
        return ZERO
    tarif = prix.prix(ligne.code, ligne.date_soins)
    juste = produit(ligne.quantite, min(ligne.prix_unitaire, tarif.prix))
    return min(ligne.montant, juste)


# The statement of differences, in Excel (D10).

TITRES = ("Ligne", "Numéro du bon", "Patient", "Date des soins", "Acte", "Quantité",
          "Prix unitaire", "Montant", "Montant admis", "Montant contesté", "Anomalies",
          "Décision du Social")  # fmt: skip
LARGEURS = dict(zip(TITRES, (8, 16, 34, 15, 44, 10, 14, 14, 14, 16, 80, 50), strict=True))


def classeur_des_ecarts(controle: Controle) -> bytes:
    facture = controle.facture
    wb = Workbook()
    ws = wb.active
    ws.title = "État des écarts"
    ecrire_entete(ws, [(f"{t} ({facture.devise})" if t.startswith("Montant") else t, FOND)
                       for t in TITRES], lambda titre: LARGEURS[titre.split(" (")[0]])  # fmt: skip
    rang = 1
    for position, c in enumerate(controle.lignes, start=1):
        if not c.anomalies and c.ligne.admis is None:
            continue
        rang += 1
        ligne = c.ligne
        acte = " — ".join(filter(None, (ligne.code, ligne.libelle)))
        raisons = " ".join(f"{code.label} : {texte}" for code, texte in c.anomalies)
        valeurs = (position, ligne.numero_bon, ligne.patient, ligne.date_soins, acte,
                   ligne.quantite, ligne.prix_unitaire, ligne.montant, c.admis, c.conteste,
                   raisons, ligne.motif_admis)  # fmt: skip
        for colonne, valeur in enumerate(valeurs, start=1):
            if isinstance(valeur, str):
                ecrire_texte(ws, rang, colonne, valeur)
            else:
                cellule = ws.cell(row=rang, column=colonne, value=valeur)
                if colonne == 4:
                    cellule.number_format = "dd/mm/yyyy"
                elif colonne > 6:
                    cellule.number_format = "#,##0.00"
    ws.freeze_panes = "D2"
    totaux = wb.create_sheet("Totaux")
    totaux.column_dimensions["A"].width, totaux.column_dimensions["B"].width = 44, 40
    for libelle, valeur in (
        ("Prestataire", str(facture.prestataire)),
        ("Facture", facture.numero),
        ("Mois", f"{facture.mois:%m/%Y}"),
        ("Devise", facture.devise),
        ("Total écrit sur la facture", facture.total_annonce),
        ("Somme des lignes", controle.somme),
        ("Montant à payer", controle.a_payer),
        ("Montant contesté", controle.conteste),
        ("Lignes", len(controle.lignes)),
        ("Lignes en anomalie", len(controle.en_anomalie)),
    ):
        totaux.append([libelle, None])
        rang = totaux.max_row
        if isinstance(valeur, str):
            ecrire_texte(totaux, rang, 2, valeur)
        else:
            totaux.cell(row=rang, column=2, value=valeur).number_format = (
                "0" if isinstance(valeur, int) else "#,##0.00"
            )
    sortie = BytesIO()
    wb.save(sortie)
    return sortie.getvalue()
