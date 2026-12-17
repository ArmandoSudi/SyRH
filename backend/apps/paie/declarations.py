"""The figures to declare to the CNSS, the DGI, the INPP and the ONEM (registers and returns D8 to
D14, specs/2026-12-17-registers-and-returns), from the saved payslips. An item says its body in
« Rubriques »; a share of the ARPTC without a rate is named, never counted as zero."""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from .ecarts import nom_mois
from .etats import (
    LIGNE,
    MONTANT,
    NOMBRE,
    PART_ARPTC,
    SOUS_TOTAL,
    TAUX,
    TEXTE,
    TITRE,
    TOTAL,
    Colonne,
    Dresseur,
    N,
    Paye,
    R,
    Rang,
    Tableau,
    avis_sans_taux,
    sans_taux,
)
from .models import (
    BaseCalcul,
    BulletinPaie,
    LigneBulletin,
    Organisme,
    RubriquePaie,
)

A_RENSEIGNER = "à renseigner"
EN_COURS = "en cours"
MOIS_ANTERIEURS = "Mois antérieurs : rappels et rattrapages"
AFFILIATION = "Affiliation en cours : à déclarer une fois le numéro CNSS reçu"
SANS_RUBRIQUE = "Aucune rubrique n'est déclarée à cet organisme : voyez « Paie › Rubriques »."
DEJA_COMPTEE = (
    "CNSS rattrapée après une affiliation : la part de l'ARPTC est dans l'état du mois d'origine."
)
SANS_BASE = "Un rappel sans base connue : lisez-la dans le bulletin de l'agent."


@dataclass
class _Part:
    """What an agent, or the ARPTC for them, owes a body."""

    montant: Decimal = Decimal("0.00")
    taux: Decimal | None = None
    lignes: int = 0

    def ajouter(self, ligne: LigneBulletin) -> None:
        self.montant += ligne.montant
        memes = self.lignes == 0 or self.taux is not None
        if ligne.nature == N.COTISATION_PATRONALE:  # several shares of a body add up their rates
            self.taux = (self.taux or 0) + ligne.taux if memes and ligne.taux is not None else None
        else:
            self.taux = ligne.taux if self.lignes == 0 else None
        self.lignes += 1


@dataclass
class _Declaree:
    """A row: an agent, for a month."""

    bulletin: BulletinPaie
    mois: date
    base: Decimal | None = None
    agent: _Part = field(default_factory=_Part)
    arptc: _Part = field(default_factory=_Part)
    en_attente: bool = False
    rattrapage: bool = False

    def part(self, nature: str) -> _Part:
        return self.arptc if nature == N.COTISATION_PATRONALE else self.agent


def _sur_salaire(ligne: LigneBulletin) -> bool:
    """Whether the base of the line is the base salary (D14)."""
    rubrique = ligne.rubrique
    return rubrique.role in (R.CNSS, R.IPR) or rubrique.base == BaseCalcul.SALAIRE_BASE


class Declaration:
    """The return of a body for a month."""

    def __init__(self, paye: Paye, organisme: str):
        self.paye, self.organisme = paye, organisme
        ouvertes = RubriquePaie.objects.ouvertes(paye.mois).filter(organisme=organisme)
        natures = {li.nature for b in paye.bulletins for li in self._siennes(b)}
        natures |= {r.nature for r in ouvertes}
        self.a_part_agent = N.RETENUE in natures
        self.a_part_arptc = N.COTISATION_PATRONALE in natures
        self.manquantes = [r for r in sans_taux(paye.mois) if r.organisme == organisme]
        self.lignes = [d for b in paye.bulletins for d in self._declarees(b)]

    def _siennes(self, b: BulletinPaie) -> list[LigneBulletin]:
        return [li for li in b.lignes.all() if li.rubrique.organisme == self.organisme]

    def _declarees(self, b: BulletinPaie) -> list[_Declaree]:
        """The month first, then the earlier ones."""
        par_mois: dict[tuple, _Declaree] = {}
        for li in self._siennes(b):
            cle = (li.mois or self.paye.mois, li.rappel_id)
            ligne = par_mois.setdefault(cle, _Declaree(b, cle[0]))
            ligne.part(li.nature).ajouter(li)
            ligne.en_attente |= li.en_attente
            ligne.rattrapage |= li.mois is not None and li.rappel_id is None
            if ligne.base is None:
                ligne.base = li.base
        if self.manquantes and (self.paye.mois, None) not in par_mois:
            sur_brut = self.manquantes[0].base == BaseCalcul.BRUT
            base = b.total_brut if sur_brut else b.base_cotisations
            if base:
                par_mois[self.paye.mois, None] = _Declaree(b, self.paye.mois, base)
        for (_, rappel), ligne in par_mois.items():
            if rappel and ligne.base is None:
                ligne.base = self._base_du_rappel(b, rappel)
        return sorted(par_mois.values(), key=lambda d: (d.mois != self.paye.mois, d.mois))

    def _base_du_rappel(self, b: BulletinPaie, rappel: int) -> Decimal | None:
        """Another contribution of the adjustment has the same base, its rate being the same for
        everyone (D14)."""
        bases = (li.base for li in b.lignes.all() if li.rappel_id == rappel and _sur_salaire(li))
        siennes = [li for li in self._siennes(b) if li.rappel_id == rappel]
        if not all(_sur_salaire(li) for li in siennes):
            return None
        return next((base for base in bases if base is not None), None)

    # The table.

    def tableau(self) -> Tableau:
        # Pending or not, an earlier month is in the second part: its row names the month.
        du_mois = [d for d in self.lignes if d.mois == self.paye.mois]
        parties = [
            (f"{nom_mois(f'{self.paye.mois:%Y-%m}').capitalize()}",
             [d for d in du_mois if not d.en_attente]),
            (MOIS_ANTERIEURS, [d for d in self.lignes if d.mois != self.paye.mois]),
            (AFFILIATION, [d for d in du_mois if d.en_attente]),
        ]  # fmt: skip
        rangs = []
        for titre, lignes in parties:
            if not lignes:
                continue
            rangs.append(Rang(TITRE, [titre], (titre,)))
            rangs += [Rang(LIGNE, self._valeurs(d), (titre,)) for d in lignes]
            rangs.append(self._total(SOUS_TOTAL, "Sous-total", lignes, (titre,)))
        if rangs:
            rangs.append(self._total(TOTAL, "Total à déclarer", self.lignes, ()))
        return Tableau(
            f"Par agent, en USD — {Organisme(self.organisme).label}",
            Organisme(self.organisme).label, self._colonnes(), rangs, ("Partie",),
        )  # fmt: skip

    def _colonnes(self) -> list[Colonne]:
        colonnes = [Colonne("Matricule", TEXTE, 5), Colonne("Agent", TEXTE, 10)]
        if self.organisme == Organisme.CNSS:
            colonnes.append(Colonne("N° CNSS", TEXTE, 5))
        if self.organisme == Organisme.DGI:
            colonnes += [Colonne("Épouse", TEXTE, 2), Colonne("Enfants", NOMBRE, 2)]
        colonnes += [Colonne("Mois", TEXTE, 5), Colonne("Base", MONTANT, 4)]
        deux = self.a_part_agent and self.a_part_arptc
        if self.a_part_agent:
            taux = "Taux agent" if deux else "Taux"
            colonnes += [Colonne(taux, TAUX, 2), Colonne("Part de l'agent", MONTANT, 4)]
        if self.a_part_arptc:
            taux = "Taux ARPTC" if deux else "Taux"
            colonnes += [Colonne(taux, TAUX, 2), Colonne(PART_ARPTC, MONTANT, 4)]
        if deux:
            colonnes.append(Colonne("Total", MONTANT, 4))
        return colonnes

    def _valeurs(self, d: _Declaree) -> list:
        b = d.bulletin
        valeurs = [b.matricule, b.nom]
        if self.organisme == Organisme.CNSS:
            valeurs.append(b.numero_cnss or EN_COURS)
        if self.organisme == Organisme.DGI:
            valeurs += ["oui" if b.epouse else "", b.enfants]
        valeurs += [nom_mois(f"{d.mois:%Y-%m}"), d.base]
        if self.a_part_agent:
            valeurs += [d.agent.taux, d.agent.montant]
        manque = self.manquantes and d.mois == self.paye.mois
        if self.a_part_arptc:
            if manque:
                valeurs += [None, A_RENSEIGNER]
            elif d.rattrapage and not d.arptc.lignes:
                valeurs += [None, None]
            else:
                valeurs += [d.arptc.taux, d.arptc.montant]
        if self.a_part_agent and self.a_part_arptc:
            valeurs.append(A_RENSEIGNER if manque else d.agent.montant + d.arptc.montant)
        return valeurs

    def _total(self, genre: str, libelle: str, lignes: list[_Declaree], groupe: tuple) -> Rang:
        """The bases add up within a part only (D13)."""
        zero = Decimal("0.00")
        agent = sum((d.agent.montant for d in lignes), zero)
        arptc = sum((d.arptc.montant for d in lignes), zero)
        connues = [d.base for d in lignes if d.base is not None]
        manque = self.manquantes and any(d.mois == self.paye.mois for d in lignes)
        valeurs = ["", libelle]
        valeurs += [""] * (self.organisme == Organisme.CNSS)
        valeurs += ["", None] if self.organisme == Organisme.DGI else []
        valeurs += ["", sum(connues, zero) if genre == SOUS_TOTAL else None]
        if self.a_part_agent:
            valeurs += [None, agent]
        if self.a_part_arptc:
            valeurs += [None, A_RENSEIGNER if manque else arptc]
        if self.a_part_agent and self.a_part_arptc:
            valeurs.append(A_RENSEIGNER if manque else agent + arptc)
        return Rang(genre, valeurs, groupe)

    def avis(self) -> list[str]:
        avis = avis_sans_taux(self.manquantes, "les montants sont à renseigner, la base est donnée")
        if not (self.a_part_agent or self.a_part_arptc):
            avis.append(SANS_RUBRIQUE)
        if self.a_part_arptc and any(d.rattrapage for d in self.lignes):
            avis.append(DEJA_COMPTEE)
        if any(d.base is None for d in self.lignes):
            avis.append(SANS_BASE)
        return avis


def dresseur(organisme: str) -> Dresseur:
    def dresser(paye: Paye) -> tuple[list[Tableau], list[str]]:
        declaration = Declaration(paye, organisme)
        return [declaration.tableau()], declaration.avis()

    return dresser
