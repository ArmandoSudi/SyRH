"""Comparing two months of an agent's pay: the difference of each item, and what caused it (control
report D3 to D11, specs/2026-12-16-control-report).

Nothing here reads the database. controle.py gives the two payslips, and the payslip of the first
month as today's files would make it.

- An item has every cause that changed something it is computed from (D7). An item that only one of
  the two months has, because of an absence for instance, has that cause alone.
- The days, the grade, the seniority, the dependants and the affiliation come from files that can be
  altered. When today's files no longer give the first month what it was paid, the difference needs
  an event validated since, or it is an anomaly (D9).
- The lines of a final settlement have that cause alone (final settlement D19).
- What a pay settles of the closed months is one cause, « Rappel », with the reasons rappels.py
  gave. Reprise compares a closed month with itself computed again, to find them (retroactive
  adjustments D16, D17, specs/2026-12-16-retroactive-adjustments).
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from apps.agents.releves import MOIS, du_mois
from apps.referentiels.models import Cle, fr

from .evenements import Evenements
from .models import (
    MODES_SAISIS,
    BaseCalcul,
    BulletinPaie,
    CauseEcart,
    LigneBulletin,
    ModeCalcul,
    NaturePret,
    NatureRubrique,
    RoleRubrique,
    RubriquePaie,
)
from .tarifs import Tarifs, cle

C = CauseEcart
N = NatureRubrique
R = RoleRubrique

ARRONDI = Decimal("0.05")
ZERO = Decimal("0.00")
MODIFIE = "dossier modifié après la paie {mois}, sans événement enregistré"
TARDIF = "enregistré après la paie {mois}"
REGLE = "réglé par un rappel"
SANS_EVENEMENT = "sans événement enregistré"
RATTRAPAGE = "rattrapage"
RAPPEL = "rappel:"  # before the key of the item adjusted
DECOMPTE = "decompte:"  # before that of an item of a final settlement
FICHES = (C.JOURS, C.GRADE, C.ANNUITE, C.DEPENDANTS, C.AFFILIATION)

# A cause and what it saw.
Vue = tuple[str, str]


def usd(montant: Decimal) -> str:
    """« +1 021,80 »."""
    signe = "+" if montant >= 0 else "−"
    return signe + f"{abs(montant):,.2f}".replace(",", " ").replace(".", ",")


def nom_mois(mois: str) -> str:
    """« 2026-12 » → « décembre 2026 »."""
    annee, numero = mois.split("-")
    return f"{MOIS[int(numero) - 1]} {annee}"


def nombre(montant: str) -> str:
    return usd(Decimal(montant))[1:]


def nom_paie(mois: date) -> str:
    """« avec la paie de novembre 2026 »."""
    return f"avec la paie {du_mois(mois)}"


@dataclass
class Poste:
    """An item of a payslip, all its lines together."""

    cle: str
    rubrique: RubriquePaie
    libelle: str
    nature: str
    montant: Decimal = ZERO
    base: Decimal | None = None

    @property
    def effet(self) -> Decimal:
        """On the net pay (D4)."""
        return -self.montant if self.nature == N.RETENUE else self.montant


class Etat:
    """What a payslip was computed from, read in its detail."""

    def __init__(self, detail: dict):
        self.jours = detail["jours_dus"]
        self.base = detail["base"]
        self.annees = detail["annees"]
        self.enfants = detail["famille"]["enfants"]
        self.epouse = detail["famille"]["epouse"]
        self.affilie = bool(detail["numero_cnss"])
        self.absence = detail["jours_absence"]
        self.sans_transport = detail["jours_sans_transport"]
        self.scolarite = detail["scolarite"]
        self.heures = {h["tranche"]: h["minutes"] for h in detail["heures"]}
        self.majorations = {h["tranche"]: h["majoration"] for h in detail["heures"]}
        self.interims = [(i["mensuel"], i["jours"]) for i in detail["interims"]]
        self.decisions = [(d["taux"], d["jours"], d["reduite"]) for d in detail["decisions"]]
        self.rattrapages = [r["mois"] for r in detail["rattrapages"]]
        # Absent from what was saved before phase 6.14.
        self.rappels = detail.get("rappels") or []
        self.trop_percu = detail.get("trop_percu")
        self.prets = {p["pret"]: p for p in detail.get("prets") or []}  # since phase 6.15
        self.decompte = detail.get("decompte")  # since phase 6.16
        self.regles = [e["libelle"] for e in detail["elements"] if e.get("decompte")]
        self.saisies: dict[str, list[str]] = {}
        for e in detail["elements"]:
            if e["motif"] and not e.get("decompte"):
                self.saisies.setdefault(e["code"], []).append(e["motif"])
        # Each grade with its first day, that of the first one left out.
        self.grades: list[tuple[str, str | None]] = []
        for periode in detail["periodes"]:
            for code in periode["grades"]:
                if not self.grades or self.grades[-1][0] != code:
                    self.grades.append((code, periode["du"] if self.grades else None))
        self.complet = bool(self.grades)
        if not self.complet and detail["grade"]:
            self.grades = [(detail["grade"], None)]

    @property
    def famille(self) -> tuple[int, bool]:
        return self.enfants, self.epouse

    @property
    def codes(self) -> tuple[str, ...]:
        return tuple(code for code, _ in self.grades)

    def lire(self, cause: str):
        """What D9 compares with today's files."""
        return {
            C.JOURS: self.jours, C.GRADE: self.grades, C.ANNUITE: self.annees,
            C.DEPENDANTS: self.famille, C.AFFILIATION: self.affilie,
        }[cause]  # fmt: skip


class Fiche:
    """An agent's payslip, in the form that is compared (D3)."""

    def __init__(self, bulletin: BulletinPaie, lignes: Iterable[LigneBulletin], detail: dict):
        self.bulletin = bulletin
        self.etat = Etat(detail)
        self.postes: dict[str, Poste] = {}
        for ligne in lignes:
            if ligne.nature == N.COTISATION_PATRONALE:
                continue
            nom, libelle = cle(ligne.rubrique), ligne.libelle
            if ligne.est_rappel:
                nom, libelle = RAPPEL + nom, f"Rappel, {libelle}"
            elif ligne.decompte:
                nom = DECOMPTE + nom
            elif ligne.mois:
                nom, libelle = RATTRAPAGE, f"{libelle}, rattrapage"
            poste = self.postes.get(nom)
            if poste is None:
                poste = Poste(nom, ligne.rubrique, libelle, ligne.nature)
                self.postes[nom] = poste
            poste.montant += ligne.montant
            poste.base = ligne.base


@dataclass
class EcartPoste:
    poste: Poste  # of the second month, else of the first
    avant: Decimal
    apres: Decimal
    effet: Decimal
    causes: list[str]


@dataclass
class Constat:
    """A cause of an agent's difference. `detail` is what a justification answers (D13)."""

    cause: str
    detail: str
    anomalie: bool = False

    def reponse(self) -> dict:
        return {
            "code": self.cause, "libelle": C(self.cause).label, "detail": self.detail,
            "anomalie": self.anomalie,
        }  # fmt: skip


class Comparaison:
    """An agent paid in both months. `relu`: the first month in today's files, None when they no
    longer have the agent in service."""

    def __init__(
        self,
        avant: Fiche,
        apres: Fiche,
        relu: Etat | None,
        tarifs: Tarifs,
        evenements: Evenements,
    ):
        self._avant, self._apres = avant, apres
        self._a, self._b = avant.etat, apres.etat
        self._relu, self._tarifs, self._evenements = relu, tarifs, evenements
        self._agent = apres.bulletin.agent_id
        self._vus: dict[str, list[str]] = {}
        self.postes: list[EcartPoste] = []
        self._inconnus: list[str] = []
        for nom in [*apres.postes, *(p for p in avant.postes if p not in apres.postes)]:
            if self._change(nom):
                self.postes.append(self._ecart(nom))
        rang = N.values.index
        self.postes.sort(key=lambda e: (rang(e.poste.nature), e.poste.rubrique.ordre, e.poste.cle))

    def _effet(self, nom: str) -> Decimal:
        """What the item adds to the net pay from one month to the other."""
        a, b = self._avant.postes.get(nom), self._apres.postes.get(nom)
        return (b.effet if b else ZERO) - (a.effet if a else ZERO)

    def _change(self, nom: str) -> bool:
        return self._effet(nom) != 0

    def _ecart(self, nom: str) -> EcartPoste:
        a, b = self._avant.postes.get(nom), self._apres.postes.get(nom)
        poste, effet = b or a, self._effet(nom)
        vues = self._causes(nom)
        if not vues:
            if abs(effet) <= ARRONDI:
                vues = [(C.ARRONDI, "centimes de l'arrondi")]
            else:
                self._inconnus.append(f"{poste.libelle} : {usd(effet)} USD")
                vues = [(C.SANS_CAUSE, "")]
        for cause, texte in vues:
            siens = self._vus.setdefault(cause, [])
            if texte and texte not in siens:
                siens.append(texte)
        ordre = C.values.index
        return EcartPoste(
            poste, a.montant if a else ZERO, b.montant if b else ZERO, effet,
            sorted({cause for cause, _ in vues}, key=ordre),
        )  # fmt: skip

    @property
    def constats(self) -> list[Constat]:
        """D11: one per cause."""
        resultat = []
        for cause in sorted(self._vus, key=C.values.index):
            if cause == C.RAPPEL:
                resultat.append(self._rappel())
                continue
            textes = self._inconnus if cause == C.SANS_CAUSE else self._vus[cause]
            constat = Constat(cause, " ; ".join(textes), cause == C.SANS_CAUSE)
            if cause in FICHES:
                self._dater(constat)
            resultat.append(constat)
        return resultat

    def _rappel(self) -> Constat:
        if self._b.rappels:
            return constat_rappel(self._b)
        return Constat(C.RAPPEL, f"Rappels payés {nom_paie(self._tarifs.avant.mois)} seulement")

    def _dater(self, constat: Constat) -> None:
        """D8, D9: the event, and whether today's files still give what the first month paid."""
        cause = constat.cause
        if dates := self._evenements.dates(self._agent, cause):
            constat.detail += f", {dates}"
        if not self._altere(cause):
            return
        if regle_par_rappel(self._b, self._tarifs.avant.mois, cause):
            constat.detail += f" — {REGLE}"
            return
        constat.anomalie = not self._evenements.tardif(self._agent, cause)
        suite = MODIFIE if constat.anomalie else TARDIF
        constat.detail += f" — {suite.format(mois=du_mois(self._tarifs.avant.mois))}"

    def _altere(self, cause: str) -> bool:
        if self._relu is None:
            return cause == C.JOURS
        if cause == C.GRADE and not self._relu.complet:
            return self._relu.codes != self._a.codes[-1:]
        return self._relu.lire(cause) != self._a.lire(cause)

    # What each item is computed from (D7).

    def _causes(self, nom: str) -> list[Vue]:
        if nom == RATTRAPAGE:
            mois = sorted({*self._a.rattrapages, *self._b.rattrapages})
            return [(C.RATTRAPAGE, "Mois rattrapés : " + ", ".join(map(nom_mois, mois)))]
        if nom.startswith(RAPPEL):
            return [(C.RAPPEL, "")]
        if nom.startswith(DECOMPTE):
            return [(C.DECOMPTE, texte_decompte(self._b, self._tarifs.avant.mois))]
        if nom == R.TROP_PERCU:
            return [(C.TROP_PERCU, self._trop_percu())]
        if nom in (R.PRET, R.AVANCE, R.PRET_BANCAIRE):
            return self._prets(nom)
        poste = self._apres.postes.get(nom) or self._avant.postes[nom]
        if poste.rubrique.mode_calcul in MODES_SAISIS:
            return self._saisie(poste)
        tarifs = self._tarifs
        if rubrique := tarifs.rubrique(nom):
            vue = (C.RUBRIQUE, rubrique)
            if not tarifs.ouvertes(nom, tarifs.avant) or not tarifs.ouvertes(nom, tarifs.apres):
                return [vue]
            return [vue, *self._calcul(nom, poste)]
        return self._calcul(nom, poste)

    def _calcul(self, nom: str, poste: Poste) -> list[Vue]:
        a, b = self._a, self._b
        match poste.rubrique.role:
            case R.ANCIENNETE:
                vue = (C.ANNUITE, f"Années d'ancienneté : {a.annees} → {b.annees}")
                return self._avec(vue, a.annees, b.annees, self._par_jour(nom))
            case R.ALLOCATIONS_FAMILIALES:
                autres = self._jours() + self._base() + self._bareme(nom)
                return self._avec(self._famille(), any(a.famille) and a.famille,
                                  any(b.famille) and b.famille, autres)  # fmt: skip
            case R.TRANSPORT:
                vue = (
                    C.MALADIE,
                    f"Jours sans transport : {a.sans_transport} → {b.sans_transport}",
                )
                propres = [vue] if a.sans_transport != b.sans_transport else []
                return propres + self._par_jour(nom)
            case R.PRIME_SCOLARITE:
                return self._scolarite(nom)
            case R.INTERIM:
                jours = [sum(j for _, j in e.interims) for e in (a, b)]
                vue = (C.INTERIM, f"Jours d'intérim : {jours[0]} → {jours[1]}")
                return self._avec(vue, a.interims, b.interims, self._par_jour(nom))
            case R.HEURES_SUP:
                return self._heures()
            case R.ABSENCE:
                return self._absence(R.SALAIRE_BASE, R.TRANSPORT)
            case R.DECISION:
                return self._decision()
            case R.CNSS if a.affilie != b.affilie:
                return [(C.AFFILIATION, "Numéro CNSS enregistré" if b.affilie
                         else "Plus de numéro CNSS")]  # fmt: skip
            case R.CNSS | R.IPR:
                return self._taux(nom, poste)
        if poste.rubrique.mode_calcul == ModeCalcul.TAUX_BASE:
            return self._taux(nom, poste)
        return self._par_jour(nom)  # the base salary, the housing, an item per grade

    @staticmethod
    def _avec(propre: Vue, avant, apres, autres: list[Vue]) -> list[Vue]:
        """The item's own cause, alone when one of the months has nothing to pay for it."""
        if bool(avant) != bool(apres):
            return [propre]
        return ([propre] if avant != apres else []) + autres

    def _par_jour(self, nom: str) -> list[Vue]:
        return self._jours() + self._grade() + self._base() + self._bareme(nom)

    def _jours(self) -> list[Vue]:
        a, b = self._a.jours, self._b.jours
        return [] if a == b else [(C.JOURS, f"Jours : {a} → {b}")]

    def _grade(self) -> list[Vue]:
        a, b = self._a, self._b
        if a.grades == b.grades and len(a.grades) == 1:
            return []
        return [(C.GRADE, f"Grade {' puis '.join(a.codes)} → {' puis '.join(b.codes)}")]

    def _famille(self) -> Vue:
        a, b = self._a, self._b
        textes = []
        if a.enfants != b.enfants:
            textes.append(f"Enfants à charge : {a.enfants} → {b.enfants}")
        if a.epouse != b.epouse:
            avant, apres = ("oui" if e.epouse else "non" for e in (a, b))
            textes.append(f"Épouse à charge : {avant} → {apres}")
        return C.DEPENDANTS, ", ".join(textes)

    def _trop_percu(self) -> str:
        trop = self._b.trop_percu
        if trop is None:
            return f"Réglé {nom_paie(self._tarifs.avant.mois)}"
        return f"Retenu : {nombre(trop['repris'])} USD, reste dû : {nombre(trop['reste'])} USD"

    def _prets(self, role: str) -> list[Vue]:
        """What happened to each loan of the item (advances and loans D18)."""
        a, b = self._a.prets, self._b.prets
        vues = []
        for pk in dict.fromkeys([*a, *b]):
            avant, apres = a.get(pk), b.get(pk)
            pret = apres or avant
            if NaturePret(pret["nature"]).role != role:
                continue
            if (avant and avant["montant"]) != (apres and apres["montant"]):
                nom = f"{pret['libelle']} de {nombre(pret['total'])} USD"
                vues.append((C.PRET, f"{nom} : {self._pret(avant, apres)}"))
        return vues

    def _pret(self, avant: dict | None, apres: dict | None) -> str:
        if apres is None:
            if not Decimal(avant["reste"]):
                return f"remboursé {nom_paie(self._tarifs.avant.mois)}"
            return "remboursé ou arrêté"
        reste = f"reste {nombre(apres['reste'])} USD"
        if apres.get("solde"):
            retenu = f"{nombre(apres['montant'])} USD retenus avec le décompte final"
            return f"{retenu}, {reste}" if Decimal(apres["reste"]) else f"{retenu}, soldé"
        if apres["suspendu"]:
            return f"retenue suspendue, {reste}"
        if apres["reduite"]:
            return (
                f"{nombre(apres['montant'])} USD retenus au lieu de {nombre(apres['du'])}, "
                f"limite du net à payer, {reste}"
            )
        if not Decimal(apres["reste"]):
            return "dernière retenue"
        if avant is None:
            return f"nouvelle retenue, {reste}"
        return f"{nombre(avant['montant'])} → {nombre(apres['montant'])} USD, {reste}"

    def _base(self) -> list[Vue]:
        a, b = self._a.base, self._b.base
        label = Cle.JOURS_BASE_PAIE.label
        return [] if a == b else [(C.PARAMETRE, f"{label} : {a} → {b}")]

    def _bareme(self, *noms: str) -> list[Vue]:
        textes = (self._tarifs.bareme(nom, self._b.codes) for nom in noms)
        return [(C.BAREME, texte) for texte in textes if texte]

    def _parametre(self, nom: str) -> list[Vue]:
        texte = self._tarifs.parametre(nom)
        return [(C.PARAMETRE, texte)] if texte else []

    def _saisie(self, poste: Poste) -> list[Vue]:
        code = poste.rubrique.code
        a, b = self._a.saisies.get(code, []), self._b.saisies.get(code, [])
        if b:
            return [(C.SAISIE, f"{poste.libelle} : « {', '.join(b)} »")]
        return [(C.SAISIE, f"{poste.libelle} : « {', '.join(a)} », non reconduit")]

    def _scolarite(self, nom: str) -> list[Vue]:
        a, b = self._a, self._b
        if (a.scolarite is None) != (b.scolarite is None):
            versee = self._tarifs.avant if b.scolarite is None else self._tarifs.apres
            return [(C.SCOLARITE, f"Versée avec la paie {du_mois(versee.mois)}")]
        famille = [self._famille()] if a.enfants != b.enfants else []
        return famille + self._grade() + self._parametre(Cle.ENFANTS_MAX) + self._bareme(nom)

    def _heures(self) -> list[Vue]:
        a, b = self._a, self._b

        def total(minutes: dict) -> str:
            heures, reste = divmod(sum(minutes.values()), 60)
            return f"{heures} h {reste:02d}" if reste else f"{heures} h"

        majorations = [
            (C.BAREME, f"Majoration « {tranche} » : {taux} % → {b.majorations[tranche]} %")
            for tranche, taux in a.majorations.items()
            if b.majorations.get(tranche, taux) != taux
        ]
        autres = (
            self._grade() + self._base() + self._parametre(Cle.HEURES_JOUR_PAIE)
            + self._bareme(R.SALAIRE_BASE) + majorations
        )  # fmt: skip
        vue = (C.HEURES_SUP, f"Heures : {total(a.heures)} → {total(b.heures)}")
        return self._avec(vue, a.heures, b.heures, autres)

    def _absence(self, *baremes: str) -> list[Vue]:
        a, b = self._a.absence, self._b.absence
        vue = (C.ABSENCE, f"Jours d'absence injustifiée : {a} → {b}")
        autres = self._jours() + self._grade() + self._base() + self._bareme(*baremes)
        return self._avec(vue, a, b, autres)

    def _decision(self) -> list[Vue]:
        a, b = self._a.decisions, self._b.decisions

        def texte(decisions) -> str:
            return ", ".join(f"{taux} % sur {jours} jours" for taux, jours, _ in decisions)

        vue = (C.DECISION, f"Retenue : {texte(a) or 'aucune'} → {texte(b) or 'aucune'}")
        autres = self._jours() + self._grade() + self._base() + self._bareme(R.SALAIRE_BASE)
        if any(reduite for _, _, reduite in (*a, *b)):
            # Held at what the other deductions leave (variable items D17).
            autres += self._salaire() + self._bareme(R.CNSS, R.IPR)
        return self._avec(vue, a, b, autres)

    def _taux(self, nom: str, poste: Poste) -> list[Vue]:
        a, b = self._avant.postes.get(nom), self._apres.postes.get(nom)
        vues = self._bareme(nom)
        if a and b and a.base == b.base:
            return vues
        if poste.rubrique.base != BaseCalcul.BRUT:
            return vues + self._salaire()
        for autre in {**self._avant.postes, **self._apres.postes}.values():
            if autre.nature == N.GAIN and autre.rubrique.base != BaseCalcul.BRUT:
                if self._change(autre.cle) and not autre.cle.startswith(DECOMPTE):
                    vues += self._causes(autre.cle)
        return vues + self._salaire()

    def _salaire(self) -> list[Vue]:
        """The base salary really paid, which the contributions follow (deductions D4)."""
        vues = self._par_jour(R.SALAIRE_BASE) if self._change(R.SALAIRE_BASE) else []
        if self._change(R.ABSENCE):
            vues += self._absence(R.SALAIRE_BASE)
        return vues


class Reprise(Comparaison):
    """A closed month as it was paid, against the same month computed again: what an adjustment
    pays, and why. `tarifs` and `evenements` know when the month was last settled."""

    def _grade(self) -> list[Vue]:
        return [] if self._a.grades == self._b.grades else super()._grade()

    def _bareme(self, *noms: str) -> list[Vue]:
        # Late by definition here.
        tard = f", enregistrée après la paie {du_mois(self._tarifs.avant.mois)}"
        return [(cause, texte.replace(tard, "")) for cause, texte in super()._bareme(*noms)]

    def _dater(self, constat: Constat) -> None:
        if dates := self._evenements.dates_tardives(self._agent, constat.cause):
            constat.detail += f", {dates}"
        constat.anomalie = not self._evenements.tardif(self._agent, constat.cause)
        if constat.anomalie:
            constat.detail += f", {SANS_EVENEMENT}"


def texte_presence(cause: str, agent: int, evenements: Evenements) -> Constat:
    """A closed month that did not pay the agent and should have (ENTREE), or the reverse."""
    texte = "Non payé ce mois-là" if cause == C.ENTREE else "Payé sans être en service"
    if evenements.tardif(agent, C.JOURS):
        dates = evenements.dates_tardives(agent, C.JOURS)
        return Constat(cause, f"{texte}, {dates}" if dates else texte)
    return Constat(cause, f"{texte}, {SANS_EVENEMENT}", anomalie=True)


def texte_decompte(etat: Etat, avant: date) -> str:
    """What the final settlement pays, else the month that paid it."""
    if etat.decompte is None:
        return f"Payé {nom_paie(avant)}"
    jour = date.fromisoformat(etat.decompte["sortie"])
    return f"Sortie le {fr(jour)} : {', '.join(etat.regles) or 'retenues seulement'}"


def constat_rappel(etat: Etat) -> Constat:
    """One for all the months adjusted, so that it is justified once (D17). The months with the same
    reason are told together, and the total is there: a justification holds for that amount."""
    total = sum((Decimal(r["net"]) for r in etat.rappels), ZERO)
    raisons: dict[str, list[str]] = {}
    for rappel in etat.rappels:
        for cause in rappel["causes"]:
            raisons.setdefault(cause["detail"], []).append(nom_mois(rappel["mois"]))
    textes = [f"{', '.join(mois)} : {detail}" for detail, mois in raisons.items()]
    return Constat(
        C.RAPPEL,
        " ; ".join([f"{usd(total)} USD", *textes]),
        any(c["anomalie"] for r in etat.rappels for c in r["causes"]),
    )


def regle_par_rappel(etat: Etat, mois: date, *causes: str) -> bool:
    """Whether the pay adjusts that month for one of these causes, which its « Rappel » explains."""
    return any(
        c["code"] in causes
        for r in etat.rappels
        if r["mois"] == f"{mois:%Y-%m}"
        for c in r["causes"]
    )
