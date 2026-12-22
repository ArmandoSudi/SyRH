"""What late decisions change in the closed months (retroactive adjustments,
specs/2026-12-16-retroactive-adjustments).

A closed month is computed again with today's files, scales and items, for the agents whose month
may have changed. What it gives now, less what was paid for it, is the adjustment: item by item, at
that month's rates (D1 to D3). What was paid is the month's payslip and the adjustments already paid
for it; the last of them also says how the month was computed then, so the causes are those of what
changed since (D13).

Rappels.du_mois() reads everything; prestation.calculer() then asks for each agent's."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal

from django.db.models import Sum

from apps.agents.jours_paie import fin_du_mois
from apps.agents.models import AffiliationCNSS, Agent, LigneHeures, LigneReleve
from apps.agents.releves import du_mois, valides
from apps.referentiels.models import fr
from apps.validations.models import StatutOperation
from apps.validations.serializers import nom_agent

from .cotisations import SANS_RUBRIQUE, arrondi
from .double_paie import Plage, plage
from .ecarts import Constat, Etat, Fiche, Reprise, texte_presence
from .elements import Saisies
from .evenements import Evenements
from .lignes import RubriquesParRole, lignes_du_bulletin
from .models import (
    BulletinPaie,
    CauseEcart,
    CloturePaie,
    EtatPeriode,
    LigneBulletin,
    NatureRubrique,
    PeriodePaie,
    RappelPaie,
    RoleRubrique,
    RubriquePaie,
)
from .prestation import Prestation, TropPercu, calculer
from .reponses import reponse_agent, simple
from .tarifs import Mois, Tarifs, cle
from .touches import Touches
from .variables import Variables

ZERO = Decimal("0.00")
# A change saved while a closing was computed may be dated just before it.
MARGE = timedelta(minutes=10)
IMPOSSIBLE = "Recalcul de la paie {mois} : {raison}"


@dataclass(frozen=True)
class LigneRappel:
    """An item of a closed month: what it lacked, or had in excess (D3)."""

    rubrique: RubriquePaie
    nature: str
    montant: Decimal
    base: Decimal | None = None
    taux: Decimal | None = None
    en_attente: bool = False

    @property
    def effet(self) -> Decimal:
        """On the net pay."""
        if self.nature == NatureRubrique.COTISATION_PATRONALE:
            return ZERO
        return -self.montant if self.nature == NatureRubrique.RETENUE else self.montant


@dataclass(frozen=True)
class Rappel:
    """What a pay settles of one closed month, for one agent."""

    mois: date
    lignes: list[LigneRappel]
    detail: dict | None  # the month as computed now; None: no longer in service
    constats: list[Constat]

    @property
    def net(self) -> Decimal:
        return sum((li.effet for li in self.lignes), ZERO)


@dataclass
class _Brut:
    """Before knowing whether the agent has a CNSS number now (D9)."""

    mois: date
    lignes: list[LigneRappel]
    detail: dict | None
    constats: list[Constat]
    # The CNSS of a month paid while the affiliation was pending: withheld, or left pending.
    cnss: tuple[LigneRappel, LigneRappel] | None = None

    def selon(self, affilie: bool) -> Rappel:
        lignes = list(self.lignes)
        if self.cnss:
            lignes.append(self.cnss[0] if affilie else self.cnss[1])
        return Rappel(self.mois, lignes, self.detail, self.constats)


@dataclass
class _Poste:
    """An item of a month, all its lines together."""

    rubrique: RubriquePaie
    libelle: str
    nature: str
    montant: Decimal = ZERO
    base: Decimal | None = None
    taux: Decimal | None = None
    en_attente: bool = False
    # As ecarts.Fiche reads a line.
    mois: None = None
    est_rappel: bool = False
    decompte: bool = False


@dataclass
class _Regle:
    """What was paid to an agent for a month, and how it was last computed."""

    postes: dict[tuple, _Poste] = field(default_factory=dict)
    detail: dict | None = None
    cloture: CloturePaie | None = None


def _nom(rubrique: RubriquePaie, nature: str) -> tuple[str, str]:
    """The employer's share is never mixed with the agent's item."""
    return cle(rubrique), nature


def _montant(ligne) -> Decimal:
    """A pending CNSS counts in full: the catch-up withholds it (D9)."""
    return arrondi(ligne.base * ligne.taux / 100) if ligne.en_attente else ligne.montant


def _ajouter(postes: dict[tuple, _Poste], ligne, **valeurs) -> None:
    """A line of the payslip saved, or of the month computed again. A later adjustment that is
    still pending replaces the base; the others add up."""
    nom = _nom(ligne.rubrique, ligne.nature)
    poste = postes.get(nom)
    montant, base, taux = _montant(ligne), ligne.base, ligne.taux
    if poste is None or ligne.en_attente:
        postes[nom] = _Poste(
            ligne.rubrique, ligne.rubrique.libelle, ligne.nature, montant, base, taux,
            ligne.en_attente,
        )  # fmt: skip
        return
    poste.montant += montant
    connue = base is not None and poste.base is not None and taux == poste.taux
    poste.base = poste.base + base if connue else None
    poste.taux = poste.taux if connue else None


def _ecart(dus: _Poste | None, paye: _Poste | None) -> LigneRappel | None:
    modele = dus or paye
    montant = (dus.montant if dus else ZERO) - (paye.montant if paye else ZERO)
    if not montant:
        return None
    base = taux = None
    avant = paye.base if paye else ZERO
    if dus and dus.base is not None and avant is not None:
        if paye is None or paye.taux == dus.taux:
            if arrondi((dus.base - avant) * dus.taux / 100) == montant:
                base, taux = dus.base - avant, dus.taux
    return LigneRappel(modele.rubrique, modele.nature, montant, base, taux)


class Rappels:
    """The adjustments that the month starting on `mois` pays, for every agent or those given."""

    def __init__(self, mois: date, agents: Iterable[int] | None = None):
        self.mois = mois
        self._agents = None if agents is None else set(agents)
        self._par_agent: dict[int, list[_Brut]] = defaultdict(list)
        self._problemes: dict[int, list[str]] = defaultdict(list)
        self._soldes: dict[int, Decimal] = {}
        # The months the official payroll paid, once SyRH pays (parallel run D20): what changed in
        # them is named, never paid.
        self._double: Plage | None = None
        self._signales: list[tuple[int, date, _Brut | None, Decimal, list[str]]] = []
        self._rubrique: RubriquePaie | None = None
        self._rubrique_lue = False

    @classmethod
    def du_mois(cls, mois: date, agents: Iterable[int] | None = None) -> "Rappels":
        rappels = cls(mois, agents)
        if clotures := clotures_a_revoir(mois):
            rappels._lire(clotures)
        return rappels

    # What prestation.calculer() asks.

    def problemes(self, agent_id: int) -> list[str]:
        """The closed months that can no longer be computed (D8)."""
        return self._problemes.get(agent_id, [])

    def regler(self, p: Prestation) -> None:
        """Add to an agent's pay its adjustments, and withhold what it can bear of what is owed
        (D10 to D12)."""
        p.rappels = self._de(p.agent.pk, bool(p.numero_cnss))
        solde = self._soldes.get(p.agent.pk, ZERO)
        net = p.net
        repris, reporte = (min(solde, net), ZERO) if net >= 0 else (ZERO, -net)
        if not (solde or reporte):
            return
        rubrique = self._trop_percu()
        if rubrique is None:
            role = RoleRubrique.TROP_PERCU.label
            p.refuser(SANS_RUBRIQUE.format(role=role, jour=fr(self.mois)))
            return
        p.trop_percu = TropPercu(rubrique, solde, repris, reporte)

    def _de(self, agent_id: int, affilie: bool) -> list[Rappel]:
        return [brut.selon(affilie) for brut in self._par_agent.get(agent_id, [])]

    def _trop_percu(self) -> RubriquePaie | None:
        if not self._rubrique_lue:
            self._rubrique_lue = True
            self._rubrique = (
                RubriquePaie.objects.ouvertes(self.mois)
                .filter(role=RoleRubrique.TROP_PERCU)
                .first()
            )
        return self._rubrique

    def sans_paie(self, payes: Iterable[int]) -> list[dict]:
        """The agents the month does not pay, with what they are due or owe (D6, D18): the final
        settlement takes them up."""
        payes = set(payes)
        restants = {*self._par_agent, *self._problemes, *self._soldes} - payes
        if not restants:
            return []
        numeros = set(
            AffiliationCNSS.objects.filter(agent_id__in=restants).values_list("agent_id", flat=True)
        )
        resultat = []
        for agent in Agent.objects.filter(pk__in=restants):
            rappels = self._de(agent.pk, agent.pk in numeros)
            net = sum((r.net for r in rappels), ZERO) - self._soldes.get(agent.pk, ZERO)
            resultat.append({
                "agent": agent.pk,
                "matricule": agent.matricule,
                "agent_nom": nom_agent(agent),
                "mois": [f"{r.mois:%Y-%m}" for r in rappels],
                "net": f"{net:.2f}",
                "problemes": self._problemes.get(agent.pk, []),
            })  # fmt: skip
        return resultat

    def double_paie(self) -> list[dict]:
        """What SyRH finds for the months the official payroll paid, and does not pay (parallel run
        D20): the net due to the agent, negative when owed, or why it cannot be computed."""
        if not self._signales:
            return []
        numeros = {a for a, *_ in self._signales}
        agents = Agent.objects.in_bulk(numeros)
        affilies = set(
            AffiliationCNSS.objects.filter(agent_id__in=numeros).values_list("agent_id", flat=True)
        )
        resultat = [
            {
                "agent": agent, "matricule": agents[agent].matricule,
                "agent_nom": nom_agent(agents[agent]), "mois": f"{mois:%Y-%m}",
                "net": None if raisons else f"{net:.2f}", "problemes": raisons,
            }
            for agent, mois, brut, solde, raisons in self._signales
            if (net := (brut.selon(agent in affilies).net if brut else ZERO) - solde) or raisons
        ]  # fmt: skip
        return sorted(resultat, key=lambda r: (r["agent_nom"], r["matricule"], r["mois"]))

    def _a_signaler(self, mois: date) -> bool:
        return self._double is not None and mois in self._double

    # Reading.

    def _garder(self, agents: Iterable[int] | None) -> set[int] | None:
        """None for everyone, unless the month is computed for some only."""
        if agents is None:
            return self._agents
        return set(agents) if self._agents is None else self._agents & set(agents)

    def _lire(self, clotures: list[CloturePaie]) -> None:
        double = plage()
        self._double = double if double is not None and self.mois not in double else None
        self._lire_soldes(clotures)
        derniere = clotures[-1] if clotures[-1].calcule_le else None
        suspens = set()
        if derniere is not None:
            suspens = {a["agent"] for a in derniere.calcul.get("rappels_sans_paie", [])}
        lus: dict[datetime, Touches] = {}
        for cloture in clotures:
            mois = cloture.periode.mois
            # The last closing settled every month before it: only what changed since counts.
            repere = derniere or cloture
            depuis = (repere.calcule_le or repere.date_creation) - MARGE
            if depuis not in lus:
                lus[depuis] = Touches(depuis)
            touches = lus[depuis].agents(mois)
            if touches is not None:
                touches |= suspens | _corriges(mois, repere.periode.mois, self.mois)
            choix = self._garder(touches)
            if choix is None or choix:
                self._comparer(cloture, choix, clotures)

    def _lire_soldes(self, clotures: list[CloturePaie]) -> None:
        """What a month of the run left to the next one is not withheld after the switch. It is
        named by the first month SyRH pays only: it would come back each month."""
        siens = [c for c in clotures if not self._a_signaler(c.periode.mois)]
        self._soldes = _soldes(siens, self._agents)
        dernier = clotures[-1].periode.mois
        if self._a_signaler(dernier):
            autres = _soldes([c for c in clotures if c not in siens], self._agents)
            self._signales += [
                (agent, dernier, None, solde, []) for agent, solde in autres.items() if solde > 0
            ]

    def _comparer(
        self, cloture: CloturePaie, agents: set[int] | None, clotures: list[CloturePaie]
    ) -> None:
        mois = cloture.periode.mois
        regles = _regles(cloture, agents, clotures)
        affilies = dict(_bulletins(cloture, agents).values_list("agent_id", "numero_cnss"))
        variables = Variables(mois, agents, releves_au=self.mois)
        relus = calculer(
            mois, agents, variables, Saisies(mois, agents),
            affilies={agent: bool(numero) for agent, numero in affilies.items()},
        )  # fmt: skip
        roles = RubriquesParRole(mois, fin_du_mois(mois))
        # The causes need the rules and the events since the month was last settled.
        par_repere: dict[int, list[tuple]] = defaultdict(list)
        vus = set()
        for p in relus:
            agent = p.agent.pk
            vus.add(agent)
            if p.problemes:
                raisons = [
                    IMPOSSIBLE.format(mois=du_mois(mois), raison=raison) for raison in p.problemes
                ]
                if self._a_signaler(mois):
                    self._signales.append((agent, mois, None, ZERO, raisons))
                else:
                    self._problemes[agent] += raisons
                continue
            dus: dict[tuple, _Poste] = {}
            for ligne in lignes_du_bulletin(p, mois, roles):
                _ajouter(dus, _LigneLue.de(ligne))
            regle = regles.get(agent) or _Regle()
            if brut := self._brut(mois, dus, regle):
                brut.detail = simple(reponse_agent(variables.source, p))
                par_repere[(regle.cloture or cloture).pk].append((agent, brut, dus, regle))
        for agent, regle in regles.items():
            if agent not in vus and (brut := self._brut(mois, {}, regle)):
                par_repere[regle.cloture.pk].append((agent, brut, {}, regle))
        par_numero = {c.pk: c for c in clotures}
        for numero, cas in par_repere.items():
            self._expliquer(mois, par_numero[numero], cas)

    def _brut(self, mois: date, dus: dict, regle: _Regle) -> _Brut | None:
        brut = _Brut(mois, [], None, [])
        for nom in dict.fromkeys([*dus, *regle.postes]):
            du, paye = dus.get(nom), regle.postes.get(nom)
            ecart = _ecart(du, paye)
            if ecart is None:
                continue
            if du is not None and du.en_attente:
                attente = LigneRappel(
                    ecart.rubrique, ecart.nature, ZERO, du.base, du.taux, en_attente=True
                )
                brut.cnss = (ecart, attente)
            else:
                brut.lignes.append(ecart)
        return brut if brut.lignes or brut.cnss else None

    def _expliquer(self, mois: date, repere: CloturePaie, cas: list[tuple]) -> None:
        """Why each month changed (D16, D17)."""
        if self._a_signaler(mois):
            self._signales += [(agent, mois, brut, ZERO, []) for agent, brut, *_ in cas]
            return
        avant, apres = Mois(mois, repere.date_creation), Mois(mois)
        tarifs = Tarifs(avant, apres)
        evenements = Evenements([agent for agent, *_ in cas], avant, apres)
        for agent, brut, dus, regle in cas:
            if regle.detail is None or brut.detail is None:
                cause = CauseEcart.ENTREE if regle.detail is None else CauseEcart.SORTIE
                brut.constats = [texte_presence(cause, agent, evenements)]
            else:
                bulletin = BulletinPaie(agent_id=agent)
                brut.constats = Reprise(
                    Fiche(bulletin, regle.postes.values(), regle.detail),
                    Fiche(bulletin, dus.values(), brut.detail),
                    Etat(brut.detail), tarifs, evenements,
                ).constats  # fmt: skip
            self._par_agent[agent].append(brut)


@dataclass
class _LigneLue:
    """A line of lignes_du_bulletin(), read as a saved one."""

    rubrique: RubriquePaie
    nature: str
    montant: Decimal
    base: Decimal | None
    taux: Decimal | None
    en_attente: bool

    @classmethod
    def de(cls, ligne) -> "_LigneLue":
        valeurs = ligne.valeurs
        return cls(
            ligne.rubrique, ligne.nature, ligne.montant, valeurs.get("base"), valeurs.get("taux"),
            valeurs.get("en_attente", False),
        )  # fmt: skip


def clotures_a_revoir(mois: date) -> list[CloturePaie]:
    """The closings with figures before `mois`, the oldest first; none unless every month before it
    is closed (D4, D7)."""
    periodes = list(
        PeriodePaie.objects.filter(mois__lt=mois)
        .prefetch_related("clotures__operation")
        .order_by("mois")
    )
    if any(p.etat != EtatPeriode.CLOTUREE for p in periodes):
        return []
    clotures = []
    for periode in periodes:
        cloture = periode.cloture
        if cloture.calcul is not None:
            cloture.periode = periode  # read already
            clotures.append(cloture)
    return clotures


def _soldes(clotures: list[CloturePaie], agents: set[int] | None) -> dict[int, Decimal]:
    """What each agent still owes: what the payslips postponed and have not withheld (D11)."""
    lignes = LigneBulletin.objects.filter(
        rubrique__role=RoleRubrique.TROP_PERCU, rappel__isnull=True, bulletin__cloture__in=clotures
    )
    if agents is not None:
        lignes = lignes.filter(bulletin__agent_id__in=agents)
    sommes = lignes.order_by().values_list("bulletin__agent_id").annotate(Sum("montant"))
    return {agent: -somme for agent, somme in sommes if somme}


def _corriges(mois: date, apres: date, jusqu_a: date) -> set[int]:
    """The agents whose month a statement validated since has corrected (D5)."""
    releves = valides().filter(mois__gt=apres, mois__lte=jusqu_a)
    return {
        agent
        for modele in (LigneReleve, LigneHeures)
        for agent in modele.objects.filter(releve__in=releves, mois=mois)
        .order_by()
        .values_list("agent_id", flat=True)
    }


def _bulletins(cloture: CloturePaie, agents: set[int] | None):
    tous = cloture.bulletins.all()
    return tous if agents is None else tous.filter(agent_id__in=agents)


def _regles(
    cloture: CloturePaie, agents: set[int] | None, clotures: list[CloturePaie]
) -> dict[int, _Regle]:
    """By agent, what the month's payslip and the adjustments since have paid for it."""
    mois = cloture.periode.mois
    regles: dict[int, _Regle] = {}
    bulletins = _bulletins(cloture, agents).only("agent_id", "detail")
    for bulletin in bulletins.prefetch_related("lignes__rubrique"):
        regle = regles[bulletin.agent_id] = _Regle(detail=bulletin.detail, cloture=cloture)
        for ligne in bulletin.lignes.all():
            # The catch-up, the adjustments and the trop-perçu of that pay belong to other months,
            # the instalment of a loan and a final settlement to no month (advances and loans D12,
            # final settlement D13).
            if (
                ligne.mois is None
                and ligne.pret_id is None
                and not ligne.decompte
                and ligne.rubrique.role != RoleRubrique.TROP_PERCU
            ):
                _ajouter(regle.postes, ligne)
    rappels = RappelPaie.objects.filter(
        mois=mois, bulletin__cloture__in=clotures,
        bulletin__cloture__operation__statut=StatutOperation.VALIDEE,
    )  # fmt: skip
    if agents is not None:
        rappels = rappels.filter(bulletin__agent_id__in=agents)
    par_numero = {c.pk: c for c in clotures}
    for rappel in (
        rappels.select_related("bulletin")
        .defer("bulletin__detail")
        .prefetch_related("lignes__rubrique")
        .order_by("bulletin__cloture__periode__mois")
    ):
        regle = regles.setdefault(rappel.bulletin.agent_id, _Regle())
        regle.detail = rappel.detail
        regle.cloture = par_numero[rappel.bulletin.cloture_id]
        for ligne in rappel.lignes.all():
            _ajouter(regle.postes, ligne)
    return regles
