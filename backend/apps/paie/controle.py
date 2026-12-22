"""The control report of a month: each agent's pay against another month's, with the entries, the
exits and the totals (control report D1 to D5, D9 to D11, specs/2026-12-16-control-report).

comparer() returns plain values, ready for the API, the files and the closing that keeps them.
lire() gives the report of a month, saved or computed, with its justifications."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError

from apps.agents.releves import du_mois
from apps.validations.serializers import nom_agent, nom_utilisateur

from . import bulletins
from .calcul_mois import PaieDuMois
from .ecarts import (
    MODIFIE,
    REGLE,
    TARDIF,
    Comparaison,
    Constat,
    Etat,
    Fiche,
    constat_rappel,
    nom_paie,
    regle_par_rappel,
    texte_decompte,
)
from .evenements import Evenements
from .models import CauseEcart, CloturePaie, EtatPeriode, JustificationEcart, PeriodePaie
from .reponses import reponse_agent, simple
from .tarifs import Mois, Tarifs

C = CauseEcart
VARIATION, ENTREE, SORTIE = "variation", "entree", "sortie"
TOTAUX = ("total_brut", "avantages", "total_retenues", "net")
MOIS_CLOTURE = "Ce mois a été clôturé avant l'enregistrement des chiffres : il n'en a pas."
REFERENCE_REFUSEE = "Choisissez un mois antérieur dont les chiffres sont enregistrés."
SANS_EVENEMENT = "Aucun événement enregistré entre les deux mois"


def reference(periode: PeriodePaie) -> CloturePaie | None:
    """The closing of the month just before, when it has figures (D1)."""
    avant = (
        PeriodePaie.objects.prefetch_related("clotures__operation")
        .filter(mois__lt=periode.mois)
        .order_by("-mois")
        .first()
    )
    cloture = avant.cloture if avant else None
    return cloture if cloture is not None and cloture.fait_foi else None


def references(periode: PeriodePaie) -> list[CloturePaie]:
    """The closings with figures a month can be compared with, the latest first (D2)."""
    avant = (
        PeriodePaie.objects.prefetch_related("clotures__operation")
        .filter(mois__lt=periode.mois)
        .order_by("-mois")
    )
    return [p.cloture for p in avant if p.cloture is not None and p.cloture.fait_foi]


@dataclass(frozen=True)
class Lecture:
    """A report as it is shown. `rapport` is None when the month has nothing to be compared with."""

    rapport: dict | None
    habituelle: bool = True  # against the month just before: the one that counts (D2)
    enregistre: bool = False  # as submitted (D15)


def lire(
    periode: PeriodePaie, mois: date | None = None, agents: Iterable[int] | None = None
) -> Lecture:
    """The report of a month against `mois`, else the month just before. A ValidationError when the
    reference cannot be, or when the month was closed without figures."""
    habituelle = reference(periode)
    avant = habituelle
    if mois is not None and (habituelle is None or habituelle.periode.mois != mois):
        avant = next((c for c in references(periode) if c.periode.mois == mois), None)
        if avant is None:
            raise ValidationError({"reference": [REFERENCE_REFUSEE]})
    if avant is None:
        return Lecture(None)
    principal = avant == habituelle
    apres = periode.cloture
    if apres is not None and apres.fait_foi:
        if principal and apres.controle is not None and agents is None:
            return Lecture(apres.controle, enregistre=True)
        rapport = de_la_cloture(avant, apres, agents)
    elif periode.etat == EtatPeriode.CLOTUREE:
        raise ValidationError({"mois": [MOIS_CLOTURE]})
    else:
        rapport = du_mois_calcule(avant, PaieDuMois.calculer(periode.mois, agents), agents)
    if principal:
        joindre(rapport, periode)
    return Lecture(rapport, habituelle=principal)


def reponse_justification(justification: JustificationEcart, detail: str) -> dict:
    """`valable` is False once the anomaly reads otherwise (D13)."""
    return {
        "id": justification.pk,
        "motif": justification.motif,
        "auteur": nom_utilisateur(justification.modifie_par),
        "le": justification.date_modification.isoformat(),
        "valable": justification.constat == detail,
    }


def joindre(rapport: dict, periode: PeriodePaie) -> None:
    """Put the month's justifications beside their anomalies."""
    ecrites = {
        (j.agent_id, j.cause): j
        for j in JustificationEcart.objects.filter(periode=periode).select_related(
            "modifie_par__agent"
        )
    }
    for ligne, cause in anomalies(rapport):
        if trouvee := ecrites.get((ligne["agent"], cause["code"])):
            cause["justification"] = reponse_justification(trouvee, cause["detail"])


def a_justifier(rapport: dict) -> list[tuple[dict, dict]]:
    """The anomalies that stop the closing (D14)."""
    return [
        (ligne, cause)
        for ligne, cause in anomalies(rapport)
        if not (cause["justification"] and cause["justification"]["valable"])
    ]


def fiches_enregistrees(cloture: CloturePaie, agents: Iterable[int] | None = None) -> list[Fiche]:
    tous = cloture.bulletins.prefetch_related("lignes__rubrique")
    if agents is not None:
        tous = tous.filter(agent_id__in=agents)
    return [Fiche(b, b.lignes.all(), b.detail) for b in tous]


def fiches_calculees(construits: Iterable[tuple]) -> list[Fiche]:
    """From bulletins.construire()."""
    return [Fiche(b, lignes, simple(b.detail)) for b, lignes in construits]


def du_mois_calcule(
    avant: CloturePaie,
    paie: PaieDuMois,
    agents: Iterable[int] | None = None,
    construits: Iterable[tuple] | None = None,
) -> dict:
    """The report of a month in progress."""
    fiches = fiches_calculees(construits or bulletins.construire(paie))
    rapport = comparer(avant, Mois(paie.mois), fiches, _incomplets(paie), agents)
    return {**rapport, "rappels_double_paie": paie.rappels_double_paie}  # parallel run D20


def avant_cloture(periode: PeriodePaie, paie: PaieDuMois, construits) -> dict | None:
    """The report the closing saves, or None without a reference (D1, D15)."""
    avant = reference(periode)
    if avant is None:
        return None
    rapport = du_mois_calcule(avant, paie, construits=construits)
    joindre(rapport, periode)
    return rapport


def de_la_cloture(
    avant: CloturePaie, apres: CloturePaie, agents: Iterable[int] | None = None
) -> dict:
    """The report of two months with saved figures."""
    mois = Mois(apres.periode.mois, apres.date_creation)
    rapport = comparer(avant, mois, fiches_enregistrees(apres, agents), [], agents)
    return {**rapport, "rappels_double_paie": apres.calcul.get("rappels_double_paie", [])}


def _incomplets(paie: PaieDuMois) -> list[dict]:
    return [
        {"agent": p.agent.pk, "matricule": p.agent.matricule,
         "agent_nom": nom_agent(p.agent), "problemes": p.problemes}
        for p in paie.incompletes
    ]  # fmt: skip


def comparer(
    cloture: CloturePaie,
    apres: Mois,
    fiches: list[Fiche],
    incomplets: list[dict],
    agents: Iterable[int] | None = None,
) -> dict:
    """`cloture` is the reference; `agents` limits the report to some, for a justification."""
    avant = Mois(cloture.periode.mois, cloture.date_creation)
    anciennes = {f.bulletin.agent_id: f for f in fiches_enregistrees(cloture, agents)}
    nouvelles = {f.bulletin.agent_id: f for f in fiches}
    a_completer = {i["agent"] for i in incomplets}
    tarifs = Tarifs(avant, apres)
    evenements = Evenements({*anciennes, *nouvelles}, avant, apres)
    # The reference month in today's files (D9).
    paie = PaieDuMois.calculer(avant.mois, agents, ajuster=False)
    source = paie.variables.source
    relus = {p.agent.pk: Etat(simple(reponse_agent(source, p))) for p in paie.lignes}

    lignes, inchanges = [], 0
    for agent, fiche in nouvelles.items():
        ancienne = anciennes.get(agent)
        if ancienne is None:
            etat = fiche.etat
            if etat.decompte and not etat.jours:
                # Back on the pay for the final settlement alone (final settlement D19).
                constats = [Constat(C.DECOMPTE, texte_decompte(etat, avant.mois))]
                if etat.rappels:
                    constats.insert(0, constat_rappel(etat))
                lignes.append(_ligne(ENTREE, None, fiche, constats))
                continue
            regle = regle_par_rappel(etat, avant.mois, C.ENTREE)
            altere = agent in relus and not regle
            constats = [_presence(C.ENTREE, agent, avant, evenements, altere)]
            if regle:
                constats[0].detail += f" — {REGLE}"
            if etat.rappels:
                constats.append(constat_rappel(etat))
            lignes.append(_ligne(ENTREE, None, fiche, constats))
            continue
        comparaison = Comparaison(ancienne, fiche, relus.get(agent), tarifs, evenements)
        if comparaison.postes:
            lignes.append(
                _ligne(VARIATION, ancienne, fiche, comparaison.constats, comparaison.postes)
            )
        else:
            inchanges += 1
    for agent, ancienne in anciennes.items():
        if agent not in nouvelles and agent not in a_completer:
            if ancienne.etat.decompte and not ancienne.etat.jours:
                constat = Constat(C.DECOMPTE, f"Payé {nom_paie(avant.mois)}")
            else:
                constat = _presence(C.SORTIE, agent, avant, evenements, agent not in relus)
            lignes.append(_ligne(SORTIE, ancienne, None, [constat]))
    lignes.sort(key=lambda li: (li["agent_nom"], li["matricule"]))
    return {
        "mois": f"{apres.mois:%Y-%m}",
        "reference": f"{avant.mois:%Y-%m}",
        "totaux": {
            "avant": _totaux(anciennes.values()),
            "apres": _totaux(nouvelles.values()),
        },
        "rapprochement": _rapprochement(lignes),
        "inchanges": inchanges,
        "incomplets": incomplets,
        "agents": lignes,
    }


def _presence(cause: str, agent: int, avant: Mois, evenements: Evenements, altere: bool) -> Constat:
    """An agent paid in one of the months only. `altere`: today's files say otherwise of the first
    month."""
    # Late, the event may be dated before the two months.
    texte = evenements.dates(agent, C.JOURS) or evenements.dates_tardives(agent, C.JOURS)
    if not texte:
        return Constat(cause, SANS_EVENEMENT, anomalie=True)
    texte = texte[:1].upper() + texte[1:]
    if not altere:
        return Constat(cause, texte)
    anomalie = not evenements.tardif(agent, C.JOURS)
    suite = (MODIFIE if anomalie else TARDIF).format(mois=du_mois(avant.mois))
    return Constat(cause, f"{texte} — {suite}", anomalie)


def _ligne(genre: str, avant: Fiche | None, apres: Fiche | None, constats, postes=()) -> dict:
    qui = (apres or avant).bulletin
    net_avant = avant.bulletin.net if avant else Decimal("0.00")
    net_apres = apres.bulletin.net if apres else Decimal("0.00")
    return {
        "genre": genre,
        "agent": qui.agent_id,
        "matricule": qui.matricule,
        "agent_nom": qui.nom,
        "unite": qui.unite_id,
        "unite_nom": qui.unite_nom,
        "net_avant": f"{net_avant:.2f}",
        "net_apres": f"{net_apres:.2f}",
        "ecart": f"{net_apres - net_avant:.2f}",
        "rubriques": [
            {
                "cle": e.poste.cle,
                "libelle": e.poste.libelle,
                "nature": e.poste.nature,
                "avant": f"{e.avant:.2f}",
                "apres": f"{e.apres:.2f}",
                "effet": f"{e.effet:.2f}",
                "causes": e.causes,
            }
            for e in postes
        ],
        "causes": [
            {**c.reponse(), "justification": None} for c in constats
        ],
    }  # fmt: skip


def _totaux(fiches: Iterable[Fiche]) -> dict:
    tous = [f.bulletin for f in fiches]
    return {
        "agents": len(tous),
        **{champ: f"{sum((getattr(b, champ) for b in tous), Decimal(0)):.2f}" for champ in TOTAUX},
    }


def _rapprochement(lignes: list[dict]) -> dict:
    """From the first month's net pay to the second's (D4, REM-15)."""
    resultat = {}
    for genre in (ENTREE, SORTIE, VARIATION):
        ecarts = [Decimal(li["ecart"]) for li in lignes if li["genre"] == genre]
        resultat[genre] = {"agents": len(ecarts), "ecart": f"{sum(ecarts, Decimal(0)):.2f}"}
    return resultat


def anomalies(rapport: dict) -> list[tuple[dict, dict]]:
    """Each agent's row with its cause that needs a justification."""
    return [(li, c) for li in rapport["agents"] for c in li["causes"] if c["anomalie"]]
