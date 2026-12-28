"""The payroll registers of a month (registers D1 to D7, specs/2026-12-17-registers-and-returns),
from what its closing saved: never a new calculation. An `Etat` is plain tables, which the screen,
the PDF and the Excel file show alike (D15; etats_fichiers.py). declarations.py adds the returns."""

from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from django.db.models import Exists, OuterRef

from apps.referentiels.models import UniteOrganisationnelle
from apps.validations.models import StatutOperation

from .impression import cloture_imprimable, ligne_imprimee
from .models import (
    Bareme,
    BulletinPaie,
    LigneBulletin,
    ModeCalcul,
    NatureRubrique,
    PeriodePaie,
    RoleRubrique,
    RubriquePaie,
)

N, R = NatureRubrique, RoleRubrique
ZERO = Decimal("0.00")
SANS_UNITE = "Sans unité"
PART_ARPTC = "Part de l'ARPTC"
SANS_TAUX = (
    "Taux non renseigné pour {rubriques} à la clôture du mois : {consequence}. Le taux se saisit "
    "dans « Paie › Barèmes », pour les mois à venir."
)

# The kinds of column, then of row.
TEXTE, NOMBRE, MONTANT, TAUX = "texte", "nombre", "montant", "taux"
TITRE, LIGNE, SOUS_TOTAL, TOTAL = "titre", "ligne", "sous_total", "total"


@dataclass(frozen=True)
class Colonne:
    libelle: str
    genre: str = MONTANT
    largeur: int = 1  # its share of the width of the page


@dataclass(frozen=True)
class Rang:
    """A title has one value; the others, one per column. `groupe` is whose line it is, for the
    Excel file (D16)."""

    genre: str
    valeurs: Sequence
    groupe: Sequence = ()


@dataclass(frozen=True)
class Tableau:
    titre: str
    feuille: str  # the sheet of the Excel file
    colonnes: Sequence[Colonne]
    rangs: list[Rang]
    groupes: Sequence[str] = ()  # the columns the Excel file adds before the others


@dataclass(frozen=True)
class Etat:
    libelle: str
    fichier: str
    mois: date
    officiel: bool
    tableaux: list[Tableau]
    avis: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Paye:
    """What a closing paid."""

    mois: date
    officiel: bool
    jours_mois: int | None
    bulletins: list[BulletinPaie]  # with their lines, in the order of the payslips

    @classmethod
    def lire(cls, periode: PeriodePaie) -> "Paye":
        cloture = cloture_imprimable(periode)
        bulletins = (
            cloture.bulletins.defer("detail")
            .order_by("unite_nom", "nom", "matricule")
            .prefetch_related("lignes__rubrique", "lignes__pret__banque")
        )
        return cls(
            periode.mois,
            cloture.operation.statut == StatutOperation.VALIDEE,
            cloture.jours_mois,
            list(bulletins),
        )


# What makes the tables of a document, and its notices.
type Dresseur = Callable[[Paye], tuple[list[Tableau], list[str]]]


def somme(lignes: Iterable[LigneBulletin]) -> Decimal:
    return sum((li.montant for li in lignes), ZERO)


def de_nature(lignes: Iterable[LigneBulletin], nature: str) -> list[LigneBulletin]:
    return [li for li in lignes if li.nature == nature]


def part_arptc(b: BulletinPaie) -> Decimal:
    return somme(de_nature(b.lignes.all(), N.COTISATION_PATRONALE))


def ajouter(valeurs: Iterable[Sequence]) -> list:
    """The sum of each column."""
    return [sum(colonne[1:], colonne[0]) for colonne in zip(*valeurs, strict=True)]


def sans_taux(mois: date) -> list[RubriquePaie]:
    """The shares of the ARPTC open on the month whose rate was not known: a closing keeps no line
    of them, and locks the rates of its month."""
    versions = Bareme.objects.filter(rubrique=OuterRef("pk"), date_effet__lte=mois)
    return list(
        RubriquePaie.objects.ouvertes(mois)
        .filter(nature=N.COTISATION_PATRONALE, mode_calcul=ModeCalcul.TAUX_BASE)
        .filter(~Exists(versions))
        .order_by("ordre", "code")
    )


def avis_sans_taux(rubriques: list[RubriquePaie], consequence: str) -> list[str]:
    if not rubriques:
        return []
    noms = ", ".join(f"« {r.libelle} »" for r in rubriques)
    return [SANS_TAUX.format(rubriques=noms, consequence=consequence)]


def avis_du_registre(paye: Paye) -> list[str]:
    return avis_sans_taux(sans_taux(paye.mois), "la part de l'ARPTC est incomplète")


# Livre de paie (D4).

SECTIONS = (
    (N.GAIN, "Total brut", "total_brut"),
    (N.RETENUE, "Total des retenues", "total_retenues"),
    (N.AVANTAGE_LEGAL, "Total des avantages", "avantages"),
)


def livre(paye: Paye) -> tuple[list[Tableau], list[str]]:
    rangs = []
    for b in paye.bulletins:
        qui = (b.matricule, b.nom, b.unite_nom)
        rangs.append(Rang(TITRE, [_identite(b)], qui))
        lignes = sorted(b.lignes.all(), key=lambda li: li.pk)
        for nature, libelle, champ in SECTIONS:
            rangs += _lignes_du_livre(de_nature(lignes, nature), paye, qui)
            rangs.append(Rang(SOUS_TOTAL, ["", libelle, "", "", getattr(b, champ)], qui))
        rangs.append(Rang(SOUS_TOTAL, ["", "Net à payer", "", "", b.net], qui))
        if patronales := de_nature(lignes, N.COTISATION_PATRONALE):
            rangs += _lignes_du_livre(patronales, paye, qui)
            rangs.append(Rang(SOUS_TOTAL, ["", PART_ARPTC, "", "", somme(patronales)], qui))
    rangs += [
        Rang(TOTAL, ["", f"{libelle}, {len(paye.bulletins)} agents", "", "", montant])
        for libelle, montant in (
            *((libelle, sum((getattr(b, champ) for b in paye.bulletins), ZERO))
              for _, libelle, champ in SECTIONS),
            ("Net à payer", sum((b.net for b in paye.bulletins), ZERO)),
            (PART_ARPTC, sum(map(part_arptc, paye.bulletins), ZERO)),
        )
    ]  # fmt: skip
    colonnes = [
        Colonne("Nature", TEXTE, 4),
        Colonne("Rubrique", TEXTE, 11),
        Colonne("Quantité", TEXTE, 3),
        Colonne("Taux, base", TEXTE, 5),
        Colonne("Montant (USD)", MONTANT, 4),
    ]
    groupes = ("Matricule", "Agent", "Unité")
    return [
        Tableau("Bulletins, en USD", "Livre de paie", colonnes, rangs, groupes)
    ], avis_du_registre(paye)


def _identite(b: BulletinPaie) -> str:
    jours = f"{b.jours_dus} jour{'s' if b.jours_dus > 1 else ''} dû{'s' if b.jours_dus > 1 else ''}"
    grade = f"{b.grade_code}, échelon {b.echelon}"
    suite = [grade, b.fonction, b.unite_nom, jours, "décompte final" if b.decompte_id else ""]
    return f"{b.matricule} {b.nom} — {' — '.join(filter(None, suite))}"


def _lignes_du_livre(lignes: list[LigneBulletin], paye: Paye, qui: tuple) -> list[Rang]:
    """As the payslip prints them, in French only."""
    rangs = []
    for li in lignes:
        imprimee = ligne_imprimee(li, paye.jours_mois)
        rangs.append(
            Rang(
                LIGNE,
                [N(li.nature).label, imprimee.libelle, imprimee.quantite.removesuffix(" / d"),
                 imprimee.taux.replace("reste / left", "reste"), li.montant],
                qui,
            )
        )  # fmt: skip
    return rangs


# Journal de paie (D5).


def _au_journal(b: BulletinPaie) -> list:
    lignes = list(b.lignes.all())
    base = somme(li for li in lignes if li.rubrique.role == R.SALAIRE_BASE)
    cnss = somme(li for li in lignes if li.rubrique.role == R.CNSS)
    ipr = somme(li for li in lignes if li.rubrique.role == R.IPR)
    return [
        b.jours_dus, base, b.total_brut - base, b.total_brut, cnss, ipr,
        b.total_retenues - cnss - ipr, b.total_retenues, b.avantages, b.net, part_arptc(b),
    ]  # fmt: skip


def journal(paye: Paye) -> tuple[list[Tableau], list[str]]:
    rangs, par_unite, tous = [], defaultdict(list), []
    for b in paye.bulletins:
        par_unite[b.unite_nom or SANS_UNITE].append(b)
    for unite, bulletins in par_unite.items():
        rangs.append(Rang(TITRE, [unite], (unite,)))
        valeurs = [_au_journal(b) for b in bulletins]
        rangs += [
            Rang(LIGNE, [b.matricule, b.nom, *v], (unite,))
            for b, v in zip(bulletins, valeurs, strict=True)
        ]
        rangs.append(Rang(SOUS_TOTAL, ["", _agents(len(bulletins)), *ajouter(valeurs)], (unite,)))
        tous += valeurs
    if tous:
        rangs.append(Rang(TOTAL, ["", f"Total, {_agents(len(tous))}", *ajouter(tous)]))
    colonnes = [
        Colonne("Matricule", TEXTE, 5),
        Colonne("Agent", TEXTE, 9),
        Colonne("Jours", NOMBRE, 2),
        *(
            Colonne(libelle, MONTANT, 4)
            for libelle in ("Salaire de base", "Autres gains", "Total brut", "CNSS", "IPR",
                            "Autres retenues", "Total retenues", "Avantages légaux",
                            "Net à payer", PART_ARPTC)
        ),
    ]  # fmt: skip
    return [
        Tableau("Par agent, en USD", "Journal de paie", colonnes, rangs, ("Unité",))
    ], avis_du_registre(paye)


def _agents(nombre: int) -> str:
    return f"{nombre} agent{'s' if nombre > 1 else ''}"


# Summary by item and by service (D6, D7).


@dataclass
class _Poste:
    """An item, over several payslips."""

    code: str
    libelle: str
    nature: str
    ordre: int
    agents: set[int] = field(default_factory=set)
    du_mois: Decimal = ZERO
    rappels: Decimal = ZERO

    @property
    def total(self) -> Decimal:
        return self.du_mois + self.rappels


def postes(bulletins: Iterable[BulletinPaie]) -> list[_Poste]:
    """In the order of the payslip. An item and its successor, of the same code, are one."""
    vus: dict[tuple, _Poste] = {}
    for b in bulletins:
        for li in b.lignes.all():
            poste = vus.setdefault(
                (li.rubrique.code, li.nature),
                _Poste(li.rubrique.code, li.libelle, li.nature, li.ordre),
            )
            poste.agents.add(b.agent_id)
            if li.mois is None:
                poste.du_mois += li.montant
            else:
                poste.rappels += li.montant
    rang = N.values.index
    return sorted(vus.values(), key=lambda p: (rang(p.nature), p.ordre, p.code))


def services(bulletins: Iterable[BulletinPaie]) -> list[tuple[str, list[BulletinPaie]]]:
    """Each service with its bureaux; the agents posted above it count for their own unit."""
    unites = {
        pk: (nom, type_, parent)
        for pk, nom, type_, parent in UniteOrganisationnelle.objects.values_list(
            "pk", "nom", "type", "parent_id"
        )
    }

    def service(unite: int | None) -> int | None:
        pk = unite
        while pk is not None:
            _, type_, parent = unites[pk]
            if type_ == UniteOrganisationnelle.Type.SERVICE:
                return pk
            pk = parent
        return unite

    par_service = defaultdict(list)
    for b in bulletins:
        par_service[service(b.unite_id)].append(b)
    return sorted(
        ((unites[pk][0] if pk else SANS_UNITE, siens) for pk, siens in par_service.items()),
        key=lambda s: (s[0] == SANS_UNITE, s[0]),
    )


def recapitulatif(paye: Paye) -> tuple[list[Tableau], list[str]]:
    par_service = services(paye.bulletins)
    return [
        _par_rubrique(paye.bulletins),
        _par_service(par_service),
        _rubriques_des_services(par_service),
    ], avis_du_registre(paye)


def _par_rubrique(bulletins: list[BulletinPaie]) -> Tableau:
    rangs = []
    tous = postes(bulletins)
    noms = {
        N.GAIN: "Total brut", N.RETENUE: "Total des retenues",
        N.AVANTAGE_LEGAL: "Total des avantages", N.COTISATION_PATRONALE: PART_ARPTC,
    }  # fmt: skip
    for nature in N:
        siens = [p for p in tous if p.nature == nature]
        if not siens:
            continue
        rangs.append(Rang(TITRE, [nature.label], (nature.label,)))
        valeurs = [[p.du_mois, p.rappels, p.total] for p in siens]
        rangs += [
            Rang(LIGNE, [p.code, p.libelle, len(p.agents), *v], (nature.label,))
            for p, v in zip(siens, valeurs, strict=True)
        ]
        rangs.append(Rang(SOUS_TOTAL, ["", noms[nature], None, *ajouter(valeurs)], (nature.label,)))
    if bulletins:
        net = [
            sum((_effet(p.nature, getattr(p, champ)) for p in tous), ZERO)
            for champ in ("du_mois", "rappels", "total")
        ]
        rangs.append(Rang(TOTAL, ["", "Net à payer", len(bulletins), *net]))
    colonnes = [
        Colonne("Code", TEXTE, 3), Colonne("Rubrique", TEXTE, 10), Colonne("Agents", NOMBRE, 2),
        *(Colonne(libelle, MONTANT, 4) for libelle in ("Du mois", "Mois antérieurs", "Total")),
    ]  # fmt: skip
    return Tableau("Par rubrique, en USD", "Par rubrique", colonnes, rangs, ("Nature",))


def _effet(nature: str, montant: Decimal) -> Decimal:
    """On the net pay."""
    if nature == N.COTISATION_PATRONALE:
        return ZERO
    return -montant if nature == N.RETENUE else montant


def _par_service(par_service: list[tuple[str, list[BulletinPaie]]]) -> Tableau:
    valeurs = [
        [len(siens), *ajouter([b.total_brut, b.avantages, b.total_retenues, b.net, part_arptc(b)]
                              for b in siens)]
        for _, siens in par_service
    ]  # fmt: skip
    rangs = [Rang(LIGNE, [nom, *v]) for (nom, _), v in zip(par_service, valeurs, strict=True)]
    if valeurs:
        rangs.append(Rang(TOTAL, ["Total", *ajouter(valeurs)]))
    colonnes = [
        Colonne("Service", TEXTE, 10), Colonne("Agents", NOMBRE, 2),
        *(Colonne(libelle, MONTANT, 4)
          for libelle in ("Total brut", "Avantages légaux", "Total des retenues", "Net à payer",
                          PART_ARPTC)),
    ]  # fmt: skip
    return Tableau("Par service, en USD", "Par service", colonnes, rangs)


def _rubriques_des_services(par_service: list[tuple[str, list[BulletinPaie]]]) -> Tableau:
    rangs = []
    for nom, siens in par_service:
        rangs.append(Rang(TITRE, [nom], (nom,)))
        rangs += [
            Rang(LIGNE, [p.code, p.libelle, N(p.nature).label, len(p.agents), p.total], (nom,))
            for p in postes(siens)
        ]
        net = sum((b.net for b in siens), ZERO)
        rangs.append(Rang(SOUS_TOTAL, ["", "Net à payer", "", len(siens), net], (nom,)))
    colonnes = [
        Colonne("Code", TEXTE, 3), Colonne("Rubrique", TEXTE, 10), Colonne("Nature", TEXTE, 5),
        Colonne("Agents", NOMBRE, 2), Colonne("Montant", MONTANT, 4),
    ]  # fmt: skip
    return Tableau(
        "Rubriques de chaque service, en USD", "Rubriques des services", colonnes, rangs,
        ("Service",),
    )  # fmt: skip


# Retenues pour prêts bancaires (bank loan deductions D13 to D15,
# specs/2026-12-18-bank-loan-deductions).

SANS_RETENUE_BANCAIRE = "Aucune retenue pour un prêt bancaire ce mois-ci."


def _bancaires(paye: Paye) -> list[tuple[BulletinPaie, LigneBulletin]]:
    return [
        (b, li)
        for b in paye.bulletins
        for li in sorted(b.lignes.all(), key=lambda li: li.pk)
        if li.pret_id is not None and li.pret.banque_id is not None
    ]


def preteurs(paye: Paye) -> list:
    """The banks whose loans the month withheld, by code."""
    banques = {li.pret.banque_id: li.pret.banque for _, li in _bancaires(paye)}
    return sorted(banques.values(), key=lambda banque: (banque.code, banque.pk))


def retenues_bancaires(paye: Paye, banque) -> tuple[list[Tableau], list[str]]:
    """What the month withheld for one bank: what the ARPTC pays it. Only its own borrowers."""
    lignes = [(b, li) for b, li in _bancaires(paye) if banque and li.pret.banque_id == banque.pk]
    rangs = [
        Rang(LIGNE, [b.matricule, b.nom, li.pret.reference, li.pret.get_cause_display(),
                     li.montant, li.reste])
        for b, li in lignes
    ]  # fmt: skip
    if rangs:
        total = somme(li for _, li in lignes)
        rangs.append(Rang(TOTAL, ["", f"Total à verser, {_agents(len(rangs))}", "", "", total,
                                  sum((li.reste for _, li in lignes), ZERO)]))  # fmt: skip
    colonnes = [
        Colonne("Matricule", TEXTE, 4),
        Colonne("Agent", TEXTE, 9),
        Colonne("Référence de la banque", TEXTE, 5),
        Colonne("Cause", TEXTE, 4),
        Colonne("Retenu (USD)", MONTANT, 4),
        Colonne("Reste dû (USD)", MONTANT, 4),
    ]
    titre = f"{banque.code} — {banque.nom}, en USD" if banque else "En USD"
    avis = [] if rangs else [SANS_RETENUE_BANCAIRE]
    return [Tableau(titre, "Prêts bancaires", colonnes, rangs)], avis
