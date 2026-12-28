"""SyRH's pay of a month beside the official one, item by item (parallel run D10 to D16,
specs/2026-12-22-parallel-run), and why they differ, in writing.

comparer() returns plain values, for the API and the files. A difference is the official amount
less SyRH's; its effect is what it changes in the net pay."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.agents.models import Agent
from apps.referentiels.models import ParametreManquant
from apps.validations.serializers import nom_agent, nom_utilisateur

from . import bulletins
from .calcul_mois import PaieDuMois
from .controle import MOIS_CLOTURE
from .double_fichier import AUTRES_GAINS, AUTRES_RETENUES
from .double_paie import verifier_mois, verrouiller
from .models import (
    CauseDouble,
    EtatPeriode,
    ExplicationDouble,
    LigneBulletin,
    NatureRubrique,
    PaieOfficielle,
    PeriodePaie,
)
from .tarifs import cle

N = NatureRubrique
ZERO = Decimal("0.00")
# The keys of what is not an item. An item's is a role or a code, never with a « : ».
PRESENCE, GAINS, RETENUES = ":presence", ":autres_gains", ":autres_retenues"
ABSENT_OFFICIEL = "Absent de la paie officielle"
ABSENT_SYRH = "Absent de SyRH"
# Above it, everyone is computed at once.
QUELQUES_AGENTS = 20

MINIMUM, MAXIMUM = 10, 500
TROP_COURT = f"Écrivez l'explication en {MINIMUM} caractères au moins."
TROP_LONG = f"L'explication ne dépasse pas {MAXIMUM} caractères."
PAS_D_ECART = "Un de ces écarts n'existe plus : rechargez la comparaison."
PERSONNE = "Choisissez au moins un agent."
DEJA_RETIREE = "Cette explication a déjà été retirée."


@dataclass
class _Poste:
    libelle: str
    nature: str
    rang: tuple = (99, 0, "")
    montant: Decimal = ZERO


@dataclass
class _Paye:
    """An agent's pay on SyRH's side."""

    matricule: str
    nom: str
    unite: int | None
    unite_nom: str
    net: Decimal
    postes: dict[str, _Poste] = field(default_factory=dict)


@dataclass
class _Syrh:
    enregistre: bool
    payes: dict[int, _Paye]
    incomplets: list[dict]


def _ajouter(paye: _Paye, ligne: LigneBulletin) -> None:
    """All the lines of an item together, adjustments and catch-ups included (D11)."""
    if ligne.nature == N.COTISATION_PATRONALE:
        return
    r = ligne.rubrique
    rang = (N.values.index(ligne.nature), r.ordre, r.code)
    poste = paye.postes.setdefault(cle(r), _Poste(r.libelle, ligne.nature, rang))
    # An item whose nature changed keeps the first one: the amount then counts the other way.
    memes = (poste.nature == N.RETENUE) == (ligne.nature == N.RETENUE)
    poste.montant += ligne.montant if memes else -ligne.montant


def lire_syrh(periode: PeriodePaie, agents: Iterable[int] | None) -> _Syrh:
    """The saved payslips once the closing is submitted, the live calculation before (D10)."""
    cloture = periode.cloture
    if cloture is not None and cloture.fait_foi:
        tous = cloture.bulletins.defer("detail")
        if agents is not None:
            tous = tous.filter(agent_id__in=agents)
        construits = [(b, b.lignes.all()) for b in tous.prefetch_related("lignes__rubrique")]
        incomplets, enregistre = [], True
    elif periode.etat == EtatPeriode.CLOTUREE:
        raise ValidationError({"mois": [MOIS_CLOTURE]})
    else:
        try:
            paie = PaieDuMois.calculer(periode.mois, agents)
        except ParametreManquant as error:
            raise ValidationError({"mois": [str(error)]}) from error
        construits, enregistre = bulletins.construire(paie), False
        incomplets = [
            {"agent": p.agent.pk, "matricule": p.agent.matricule,
             "agent_nom": nom_agent(p.agent), "problemes": p.problemes}
            for p in paie.incompletes
        ]  # fmt: skip
    payes = {}
    for b, lignes in construits:
        paye = payes[b.agent_id] = _Paye(b.matricule, b.nom, b.unite_id, b.unite_nom, b.net)
        for ligne in lignes:
            _ajouter(paye, ligne)
    return _Syrh(enregistre, payes, incomplets)


def agents_du_mois(periode: PeriodePaie) -> list[tuple[str, str]]:
    """The matricule and the name of those SyRH pays, for the template (D6)."""
    syrh = lire_syrh(periode, None)
    noms = [(p.matricule, p.nom) for p in syrh.payes.values()]
    noms += [(i["matricule"], i["agent_nom"]) for i in syrh.incomplets]
    return sorted(noms, key=lambda n: (n[1], n[0]))


def _texte(montant: Decimal | None) -> str | None:
    return None if montant is None else f"{montant:.2f}"


def _ecart(poste, libelle, nature, syrh, officiel, effet, rang) -> dict:
    return {
        "poste": poste, "libelle": libelle, "nature": nature, "syrh": _texte(syrh),
        "officiel": _texte(officiel), "ecart": _texte((officiel or ZERO) - (syrh or ZERO)),
        "effet": _texte(effet), "explication": None, "_rang": rang,
    }  # fmt: skip


def _officiels(donnees: dict, ligne: dict) -> dict[str, _Poste]:
    """The official amounts of an agent, the « Autres » among them."""
    postes = {}
    for i, c in enumerate(donnees["colonnes"]):
        if (montant := ligne["postes"].get(c["cle"])) is not None:
            rang = (N.values.index(c["nature"]), i, c["code"])
            postes[c["cle"]] = _Poste(c["libelle"], c["nature"], rang, Decimal(montant))
    for nom, libelle, nature, champ in (
        (GAINS, AUTRES_GAINS, N.GAIN, "autres_gains"),
        (RETENUES, AUTRES_RETENUES, N.RETENUE, "autres_retenues"),
    ):
        montant = Decimal(ligne[champ])
        if montant:
            rang = (N.values.index(nature), 9999, "")
            postes[nom] = _Poste(libelle, nature, rang, montant)
    return postes


def _ecarts(syrh: _Paye, officiels: dict[str, _Poste]) -> list[dict]:
    ecarts = []
    for nom in dict.fromkeys([*syrh.postes, *officiels]):
        s, o = syrh.postes.get(nom), officiels.get(nom)
        modele = s or o
        ici, la = s.montant if s else ZERO, o.montant if o else ZERO
        if s and o and (s.nature == N.RETENUE) != (o.nature == N.RETENUE):
            la = -la
        if ici != la:
            effet = ici - la if modele.nature == N.RETENUE else la - ici
            ecarts.append(_ecart(nom, modele.libelle, modele.nature, ici, la, effet, modele.rang))
    ecarts.sort(key=lambda e: e["_rang"])
    return ecarts


def comparer(periode: PeriodePaie, agents: Iterable[int] | None = None) -> dict:
    """The comparison of a month of the run, for everyone or the agents given. `officiel` is None
    while its figures are not imported: nothing is compared then."""
    verifier_mois(periode)
    officielle = (
        PaieOfficielle.objects.filter(periode=periode).select_related("modifie_par__agent").first()
    )
    entete = {
        "mois": f"{periode.mois:%Y-%m}",
        "etat": periode.etat,
        "officiel": None,
        "enregistre": False,
        "incomplets": [],
        "agents": [],
    }
    if officielle is None:
        return {**entete, **_resumer([], {}, {})}
    entete["officiel"] = {
        "importe_le": officielle.date_modification.isoformat(),
        "importe_par": nom_utilisateur(officielle.modifie_par),
        "agents": officielle.agents,
        "net": _texte(officielle.net),
    }
    syrh = lire_syrh(periode, agents)
    donnees = officielle.donnees
    connus = {int(a): ligne for a, ligne in donnees["agents"].items()}
    if agents is not None:
        connus = {a: li for a, li in connus.items() if a in set(agents)}
    a_completer = {i["agent"] for i in syrh.incomplets}
    autres = {
        a.pk: a
        for a in Agent.objects.filter(pk__in=connus.keys() - syrh.payes.keys() - a_completer)
    }
    lignes = []
    for agent in {**syrh.payes, **autres}:
        paye, officiel = syrh.payes.get(agent), connus.get(agent)
        net_officiel = Decimal(officiel["net"]) if officiel else None
        if paye is None:
            a = autres[agent]
            qui = (a.matricule, nom_agent(a), None, "")
            ecarts = [_ecart(PRESENCE, ABSENT_SYRH, "", None, net_officiel, net_officiel, ())]
        else:
            qui = (paye.matricule, paye.nom, paye.unite, paye.unite_nom)
            ecarts = (
                _ecarts(paye, _officiels(donnees, officiel))
                if officiel
                else [_ecart(PRESENCE, ABSENT_OFFICIEL, "", paye.net, None, -paye.net, ())]
            )
        if ecarts:
            matricule, nom, unite, unite_nom = qui
            net = paye.net if paye else ZERO
            lignes.append({
                "agent": agent, "matricule": matricule, "agent_nom": nom, "unite": unite,
                "unite_nom": unite_nom, "net_syrh": _texte(paye.net if paye else None),
                "net_officiel": _texte(net_officiel),
                "ecart": _texte((net_officiel or ZERO) - net), "ecarts": ecarts,
            })  # fmt: skip
    lignes.sort(key=lambda li: (li["agent_nom"], li["matricule"]))
    _joindre(periode, lignes)
    resume = _resumer(lignes, syrh.payes, connus)
    for ligne in lignes:
        for e in ligne["ecarts"]:
            del e["_rang"]
    return {
        **entete, **resume, "enregistre": syrh.enregistre, "incomplets": syrh.incomplets,
        "agents": lignes,
    }  # fmt: skip


def _joindre(periode: PeriodePaie, lignes: list[dict]) -> None:
    """Put each explanation beside its difference, valid or not (D16)."""
    ecrites = {
        (x.agent_id, x.poste): x
        for x in ExplicationDouble.objects.filter(periode=periode).select_related(
            "modifie_par__agent"
        )
    }
    for ligne in lignes:
        for e in ligne["ecarts"]:
            if x := ecrites.get((ligne["agent"], e["poste"])):
                e["explication"] = {
                    "id": x.pk,
                    "cause": x.cause,
                    "cause_libelle": x.get_cause_display(),
                    "motif": x.motif,
                    "auteur": nom_utilisateur(x.modifie_par),
                    "le": x.date_modification.isoformat(),
                    "valable": (_texte(x.syrh), _texte(x.officiel)) == (e["syrh"], e["officiel"]),
                }


def expliquee(ecart: dict) -> bool:
    return bool(ecart["explication"] and ecart["explication"]["valable"])


def poste_du_total(ecart: dict) -> str:
    """An agent absent from one side counts apart from one absent from the other."""
    if ecart["poste"] != PRESENCE:
        return ecart["poste"]
    return f"{PRESENCE}:{'officiel' if ecart['officiel'] is None else 'syrh'}"


def filtrer(rapport: dict, unites=None, poste: str = "", etat: str = "") -> dict:
    """The rows of the filters, each with the differences they keep; the totals stay (D13)."""
    lignes = []
    for ligne in rapport["agents"]:
        if unites is not None and ligne["unite"] not in unites:
            continue
        ecarts = [
            e
            for e in ligne["ecarts"]
            if (not poste or poste_du_total(e) == poste)
            and (not etat or expliquee(e) == (etat == "expliques"))
        ]
        if ecarts:
            lignes.append({**ligne, "ecarts": ecarts})
    return {**rapport, "agents": lignes}


def _resumer(lignes: list[dict], payes: dict[int, _Paye], connus: dict[int, dict]) -> dict:
    """D13. An agent « À compléter » is on no side: not compared yet."""
    net_syrh = sum((p.net for p in payes.values()), ZERO)
    net_officiel = sum((Decimal(o["net"]) for o in connus.values()), ZERO)
    tous = [e for li in lignes for e in li["ecarts"]]
    causes = {c: {"cause": c, "libelle": c.label, "ecarts": 0, "effet": ZERO} for c in CauseDouble}
    postes: dict[str, dict] = {}
    for e in sorted(tous, key=lambda e: e["_rang"]):
        if expliquee(e):
            cause = causes[CauseDouble(e["explication"]["cause"])]
            cause["ecarts"] += 1
            cause["effet"] += Decimal(e["effet"])
        nom = poste_du_total(e)
        p = postes.setdefault(
            nom,
            {"poste": nom, "libelle": e["libelle"], "nature": e["nature"], "agents": 0,
             "a_expliquer": 0, "ecart": ZERO, "effet": ZERO},
        )  # fmt: skip
        p["agents"] += 1
        p["a_expliquer"] += not expliquee(e)
        p["ecart"] += Decimal(e["ecart"])
        p["effet"] += Decimal(e["effet"])
    return {
        "totaux": {
            "syrh": {"agents": len(payes), "net": _texte(net_syrh)},
            "officiel": {"agents": len(connus), "net": _texte(net_officiel)},
            "ecart": _texte(net_officiel - net_syrh),
        },
        "compares": len(payes.keys() | connus.keys()),
        "differents": len(lignes),
        "ecarts": len(tous),
        "a_expliquer": sum(not expliquee(e) for e in tous),
        "causes": [{**c, "effet": _texte(c["effet"])} for c in causes.values() if c["ecarts"]],
        "postes": [
            {**p, "ecart": _texte(p["ecart"]), "effet": _texte(p["effet"])} for p in postes.values()
        ],
    }


# The explanations (D14 to D16).


def _motif(texte) -> str:
    motif = " ".join(str(texte or "").split())
    if len(motif) < MINIMUM:
        raise ValidationError({"motif": [TROP_COURT]})
    if len(motif) > MAXIMUM:
        raise ValidationError({"motif": [TROP_LONG]})
    return motif


@transaction.atomic
def expliquer(
    periode: PeriodePaie, poste: str, agents: Iterable[int], cause: str, motif: str, auteur
) -> int:
    """Write, or correct, the same explanation of an item for the agents chosen (D15); how many."""
    verrouiller()
    motif = _motif(motif)
    agents = sorted(set(agents))
    if not agents:
        raise ValidationError({"agents": [PERSONNE]})
    if cause not in CauseDouble.values:
        raise ValidationError({"cause": ["Choisissez une cause."]})
    rapport = comparer(periode, agents if len(agents) <= QUELQUES_AGENTS else None)
    ecarts = {
        li["agent"]: e for li in rapport["agents"] for e in li["ecarts"] if e["poste"] == poste
    }
    if any(a not in ecarts for a in agents):
        raise ValidationError(PAS_D_ECART)
    ecrites = {
        x.agent_id: x
        for x in ExplicationDouble.objects.filter(periode=periode, poste=poste, agent_id__in=agents)
    }
    for agent in agents:
        x = ecrites.get(agent) or ExplicationDouble(
            periode=periode, agent_id=agent, poste=poste, cree_par=auteur
        )
        e = ecarts[agent]
        x.cause, x.motif, x.modifie_par = cause, motif, auteur
        x.syrh = None if e["syrh"] is None else Decimal(e["syrh"])
        x.officiel = None if e["officiel"] is None else Decimal(e["officiel"])
        x.save()
    return len(agents)


@transaction.atomic
def retirer(explication: ExplicationDouble, auteur) -> None:
    verrouiller()
    actuelle = ExplicationDouble.objects.filter(pk=explication.pk).first()
    if actuelle is None:
        raise ValidationError(DEJA_RETIREE)
    actuelle.delete(auteur=auteur)
