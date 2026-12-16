"""Saving a month's figures with its closing (payroll run D1 to D11, specs/2026-12-16-payroll-run):
a BulletinPaie per agent and its lines, in bulk. The audit entry is that of the closing, which
carries the number of agents and the totals."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db.models import Q

from apps.agents.jours_paie import fin_du_mois
from apps.agents.models import VALIDEE, Affectation
from apps.agents.service import dernier, par_agent
from apps.referentiels.models import Cle, Parametre, ParametreManquant, TrancheHeures
from apps.validations.serializers import nom_agent

from .models import (
    BulletinPaie,
    CloturePaie,
    LigneBulletin,
    NatureRubrique,
    RoleRubrique,
    RubriquePaie,
)
from .prestation import Prestation
from .reponses import PaieDuMois, reponse_agent, reponse_mois

A_COMPLETER = "{nombre} à compléter avant la clôture : {agents}. Voyez « Paie › Calcul »."
CITES = 5
LOT = 1000

N = NatureRubrique
R = RoleRubrique


def calculer(mois: date) -> PaieDuMois:
    """The month to save, or why it cannot be (D2)."""
    try:
        paie = PaieDuMois.calculer(mois)
    except ParametreManquant as error:
        raise ValidationError(str(error)) from error
    if incompletes := paie.incompletes:
        cites = [p.agent.matricule for p in incompletes[:CITES]]
        suite = "…" if len(incompletes) > CITES else ""
        raise ValidationError(
            A_COMPLETER.format(
                nombre=f"{len(incompletes)} agent{'s' if len(incompletes) > 1 else ''}",
                agents=", ".join(cites) + suite,
            )
        )
    return paie


def chiffres(paie: PaieDuMois) -> dict:
    """The fields of the closing (D9, D11, D23)."""

    def somme(champ):
        return sum((getattr(p, champ) for p in paie.lignes), Decimal("0.00"))

    return {
        "nombre_agents": len(paie.lignes),
        "total_brut": somme("total_brut"),
        "total_retenues": somme("total_retenues"),
        "net": somme("net"),
        "jours_mois": Parametre.valeur_au(Cle.JOURS_BASE_PAIE, paie.mois),
        "calcul": reponse_mois(paie),
    }


def construire(paie: PaieDuMois, auteur=None) -> list[tuple[BulletinPaie, list[LigneBulletin]]]:
    """The payslips of the agents computed, with their lines, none saved: those of the closing, and
    those the control report compares (control report D3)."""
    qui = {"cree_par": auteur, "modifie_par": auteur}
    fin = fin_du_mois(paie.mois)
    roles = RubriquesParRole(paie.mois, fin)
    payes = paie.calculees
    affectations = par_agent(
        Affectation.objects.filter(
            VALIDEE, agent_id__in=[p.agent.pk for p in payes], date_effet__lte=fin
        )
        .select_related("unite", "fonction")
        .order_by("date_effet", "pk")
    )
    resultat = []
    for p in payes:
        affectation = dernier(affectations.get(p.agent.pk, []), p.dernier_jour)
        bulletin = BulletinPaie(
            detail=reponse_agent(paie, p), **qui,
            **identite(p, affectation), **totaux(p),
        )  # fmt: skip
        lignes = lignes_du_bulletin(p, paie.mois, roles)
        resultat.append(
            (bulletin, [LigneBulletin(bulletin=bulletin, **qui, **li.champs()) for li in lignes])
        )
    return resultat


def enregistrer(
    cloture: CloturePaie, construits: list[tuple[BulletinPaie, list[LigneBulletin]]]
) -> None:
    """Call it in the transaction of the submission, right after the closing is created."""
    for bulletin, _ in construits:
        bulletin.cloture = cloture
    BulletinPaie.objects.bulk_create([b for b, _ in construits], batch_size=LOT)
    lignes = []
    for bulletin, siennes in construits:
        for ligne in siennes:
            ligne.bulletin = bulletin  # its number is known now
            lignes.append(ligne)
    LigneBulletin.objects.bulk_create(lignes, batch_size=LOT)


def identite(p: Prestation, affectation: Affectation | None) -> dict:
    """Who the agent was, as the payslip will print it again (D6)."""
    return {
        "agent": p.agent,
        "matricule": p.agent.matricule,
        "nom": nom_agent(p.agent),
        "numero_cnss": p.numero_cnss,
        "date_engagement": p.agent.date_engagement,
        "annees": p.annees,
        "grade": p.echelon.grade,
        "grade_code": p.echelon.grade.code,
        "grade_nom": p.echelon.grade.nom,
        "echelon": p.echelon.numero,
        "fonction": affectation.fonction.nom if affectation else "",
        "unite": affectation.unite if affectation else None,
        "unite_nom": affectation.unite.nom if affectation else "",
        "epouse": p.famille.epouse,
        "enfants": p.famille.enfants,
    }


def totaux(p: Prestation) -> dict:
    return {
        "jours_dus": p.jours_dus,
        "base_cotisations": p.base_cotisations,
        "total_brut": p.total_brut,
        "avantages": p.avantages,
        "total_retenues": p.total_retenues,
        "net": p.net,
    }


class RubriquesParRole:
    """The items the engine finds by role, over the month."""

    def __init__(self, mois: date, fin: date):
        self._par_role: dict[str, list[RubriquePaie]] = {}
        ouvertes = RubriquePaie.objects.exclude(role="").filter(
            Q(date_fermeture=None) | Q(date_fermeture__gt=mois), date_ouverture__lte=fin
        )
        for rubrique in ouvertes.order_by("date_ouverture"):
            self._par_role.setdefault(rubrique.role, []).append(rubrique)

    def lire(self, role: str, jour: date) -> RubriquePaie:
        """The item open on the day, else the month's: the absence of a period may fall after
        the item's first day while the period starts before it."""
        tenues = self._par_role[role]
        return next((r for r in tenues if r.ouverte_le(jour)), tenues[0])


@dataclass
class Ligne:
    """A line of the payslip before it is saved. The nature is the one the calculation gave the
    amount, so the lines always add up to the totals (D8)."""

    rubrique: RubriquePaie
    nature: str
    montant: Decimal
    valeurs: dict = field(default_factory=dict)

    def champs(self) -> dict:
        return {
            "rubrique": self.rubrique,
            "libelle": self.rubrique.libelle,
            "libelle_en": self.rubrique.libelle_en,
            "nature": self.nature,
            "ordre": self.rubrique.ordre,
            "montant": self.montant,
            **self.valeurs,
        }


def lignes_du_bulletin(p: Prestation, mois: date, roles: RubriquesParRole) -> list[Ligne]:
    """D7: the lines in the order of the payslip, those at zero left out but a pending CNSS."""
    lignes = _par_jours(p, roles)
    if p.scolarite and p.scolarite.total:
        lignes.append(
            Ligne(roles.lire(R.PRIME_SCOLARITE, p.famille.au), N.GAIN, p.scolarite.total,
                  {"quantite": p.scolarite.enfants, "taux_unitaire": p.scolarite.montant})
        )  # fmt: skip
    for h in p.heures:
        lignes.append(
            Ligne(roles.lire(R.HEURES_SUP, mois), N.GAIN, h.montant,
                  {"quantite": Decimal(h.minutes) / 60, "taux": h.majoration,
                   "precision": TrancheHeures(h.tranche).label})
        )  # fmt: skip
    for i in p.interims:
        lignes.append(
            Ligne(roles.lire(R.INTERIM, i.du), N.GAIN, i.montant,
                  {"jours": i.jours, "mensuel": i.mensuel})
        )  # fmt: skip
    for d in p.decisions:
        lignes.append(
            Ligne(roles.lire(R.DECISION, max(d.du, mois)), N.RETENUE, d.montant,
                  {"jours": d.jours, "taux": d.taux})
        )  # fmt: skip
    for e in p.elements:
        lignes.append(
            Ligne(e.rubrique, e.rubrique.nature, e.montant,
                  {champ: getattr(e, champ)
                   for champ in ("jours", "mensuel", "base", "taux", "quantite", "taux_unitaire")})
        )  # fmt: skip
    for nature, cotisations in ((N.RETENUE, p.retenues), (N.COTISATION_PATRONALE, p.patronales)):
        for c in cotisations:
            lignes.append(
                Ligne(c.rubrique, nature, c.montant,
                      {"base": c.base, "taux": c.taux, "en_attente": c.en_attente})
            )  # fmt: skip
    for r in p.rattrapages:
        lignes.append(
            Ligne(r.rubrique, N.RETENUE, r.montant,
                  {"base": r.base, "taux": r.taux, "mois": r.mois})
        )  # fmt: skip
    lignes = [ligne for ligne in lignes if ligne.montant or ligne.valeurs.get("en_attente")]
    rang = N.values.index
    lignes.sort(key=lambda li: (rang(li.nature), li.rubrique.ordre, li.rubrique.code))
    _verifier(p, lignes)
    return lignes


def _par_jours(p: Prestation, roles: RubriquesParRole) -> list[Ligne]:
    """What follows the days of each period: a line per item and monthly amount."""
    lignes: dict[tuple, Ligne] = {}
    for periode in p.periodes:
        for role, nature, mensuel, jours, montant in (
            (R.SALAIRE_BASE, N.GAIN, periode.salaire_mensuel, periode.jours_dus,
             periode.salaire_base),
            (R.ANCIENNETE, N.GAIN, periode.anciennete_annuelle * periode.annees,
             periode.jours_dus, periode.prime_anciennete),
            (R.ALLOCATIONS_FAMILIALES, N.GAIN, periode.famille_mensuelle, periode.jours_dus,
             periode.allocations),
            (R.LOGEMENT, N.AVANTAGE_LEGAL, periode.logement_mensuel, periode.jours_dus,
             periode.logement),
            (R.TRANSPORT, N.AVANTAGE_LEGAL, periode.transport_mensuel,
             periode.jours_dus - periode.jours_sans_transport, periode.transport),
            (R.ABSENCE, N.RETENUE, periode.salaire_mensuel + periode.transport_mensuel,
             periode.jours_absence, periode.retenue),
        ):  # fmt: skip
            if not montant:
                continue
            rubrique = roles.lire(role, periode.du)
            ligne = lignes.setdefault(
                (rubrique.pk, mensuel),
                Ligne(rubrique, nature, Decimal("0.00"), {"jours": 0, "mensuel": mensuel}),
            )
            ligne.montant += montant
            ligne.valeurs["jours"] += jours
    return list(lignes.values())


def _verifier(p: Prestation, lignes: Iterable[Ligne]) -> None:
    """D8: a payslip is never changed once saved, so one that does not add up is not saved."""
    for nature, attendu in (
        (N.GAIN, p.total_brut), (N.AVANTAGE_LEGAL, p.avantages), (N.RETENUE, p.total_retenues),
    ):  # fmt: skip
        somme = sum((li.montant for li in lignes if li.nature == nature), Decimal(0))
        if somme != attendu:
            raise RuntimeError(f"{p.agent.matricule} : {nature} {somme} au lieu de {attendu}")
